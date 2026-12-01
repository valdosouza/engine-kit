#!/usr/bin/env python3
"""score.py - the evaluator: scores the traces of a case and reads the front
(engine-kit runtime, events; evaluate-harness T59).

It reads the traces file (trace.py writes it; a person may add lines by hand) and prints,
by the formulas of skills/evaluate-harness/references/trace-and-score.md:

  - per trace, the components that its fields allow - G gate quality, R rework, H human
    load, D discipline, E escapes - the quality Q (their weighted mean) and the cost C;
  - per task kind and variant, the number of sessions, the median and the spread of Q and C;
  - per candidate, against the baseline in each task kind: the difference of the medians
    on the components both have, read against the baseline's noise band, and the verdict
    the rule proposes - promote, reject, trade-off or no evidence.

It decides nothing and writes nothing: the report is a proposal, and the owner's decision is
a numbered decision of the case.

Usage:
  python score.py <traces file> [--config FILE] [--traces] [--json]

  --config  the owner's decision, fixed before the first candidate is scored (default:
            score.json beside the traces, when it is there): "weights" (G, R, H, D, E; a
            weight of 0 leaves a component out), "minimum" (sessions per variant, default
            5), "baseline" (the baseline's name, default "baseline"), "cost" ("auto",
            "tokens", "minutes" or "none") and "decision" (the id of that decision, printed
            with every report). Without a file: equal weights, and the report says so
  --traces  also list every scored trace, the worst first within its variant
  --json    everything as JSON on stdout

How a trace is read:
  - the newest line of a session counts (an earlier one is superseded); a line with
    "late": "escaped" gives the session its E; the newest one counts;
  - a field the trace does not have gives no component: the score uses what is there;
  - a trace with no `kind` or no `variant` is scored and enters no comparison.

How two variants are compared, inside one task kind:
  - Q on the components both variants have (in at least one trace each); a trace with none
    of them is left out;
  - C in one unit for both: tokens when both have them, else minutes, else no cost axis;
  - the noise band of an axis is the baseline's own spread on it: the interquartile range
    from 10 sessions up, half the range below; a difference inside the band is "equal";
  - a variant under the minimum of sessions: no evidence, whatever its numbers.

Exit codes: 0 done; 2 usage, a file that is not there, a configuration that is wrong.

Python 3.8+, standard library only; runs under `python -I`.
"""

import argparse
import json
import os
import statistics
import sys

FORMAT = 1
COMPONENTS = ('G', 'R', 'H', 'D', 'E')
NAMES = {'G': 'gate quality', 'R': 'rework', 'H': 'human load', 'D': 'discipline', 'E': 'escapes'}
UNITS = ('tokens', 'minutes')
CONFIG_NAME = 'score.json'
DEFAULTS = {'weights': dict((c, 1) for c in COMPONENTS), 'minimum': 5, 'baseline': 'baseline', 'cost': 'auto',
            'decision': ''}
IQR_FROM = 10
VERDICTS = ('promote', 'reject', 'trade-off', 'no evidence')


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def load_config(path):
    """The owner's decision as a dict; raises ValueError on a key or a value that is not one of its own."""
    cfg = dict(DEFAULTS, weights=dict(DEFAULTS['weights']), source='the defaults (no %s beside the traces)' % CONFIG_NAME)
    if not path:
        return cfg
    with open(path, encoding='utf-8') as f:
        try:
            given = json.load(f)
        except ValueError as exc:
            raise ValueError('%s is not JSON (%s)' % (path, exc))
    if not isinstance(given, dict):
        raise ValueError('%s must hold one object' % path)
    for key, value in given.items():
        if key.startswith('_'):
            continue
        if key not in DEFAULTS:
            raise ValueError('unknown key "%s" (the keys: %s)' % (key, ', '.join(DEFAULTS)))
        if key == 'weights':
            if not isinstance(value, dict) or any(c not in COMPONENTS for c in value):
                raise ValueError('"weights" takes the components %s' % ', '.join(COMPONENTS))
            if any(not is_number(w) or w < 0 for w in value.values()):
                raise ValueError('a weight is a number, 0 or more')
            cfg['weights'].update(value)
        elif key == 'minimum':
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ValueError('"minimum" is a whole number, 1 or more')
            cfg[key] = value
        elif key == 'cost':
            if value not in ('auto', 'none') + UNITS:
                raise ValueError('"cost" is auto, tokens, minutes or none')
            cfg[key] = value
        else:
            if not isinstance(value, str) or len(value) > 80:
                raise ValueError('"%s" is a short text' % key)
            cfg[key] = value
    if not any(cfg['weights'].values()):
        raise ValueError('every weight is 0: nothing to score')
    cfg['source'] = os.path.basename(path) + (' (%s)' % cfg['decision'] if cfg['decision'] else ' (no decision id in it)')
    return cfg


def load(path):
    """{session: its newest trace}, {session: defects that escaped}, the number of lines that are not a trace."""
    traces, escaped, wrong = {}, {}, 0
    with open(path, encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                wrong += 1
                continue
            if not isinstance(obj, dict) or obj.get('trace') != FORMAT or not isinstance(obj.get('session'), str):
                wrong += 1
            elif 'late' in obj:
                if obj['late'] == 'escaped' and is_number(obj.get('value')) and obj['value'] >= 0:
                    escaped[obj['session']] = obj['value']
                else:
                    wrong += 1
            else:
                traces[obj['session']] = obj
    return traces, escaped, wrong


def components_of(trace, escaped=None):
    """The components the trace's fields allow, each from 0 to 1."""
    out = {}
    gates = trace.get('gates') if isinstance(trace.get('gates'), dict) else {}
    firsts = [gates[k] for k in ('g1_first', 'g2_first') if is_number(gates.get(k))]
    if firsts:
        g = sum(firsts) / len(firsts)
        out['G'] = min(g, 0.5) if is_number(gates.get('g2_high')) and gates['g2_high'] > 0 else g
    for field, name in (('rework', 'R'), ('corrections', 'H')):
        if is_number(trace.get(field)) and trace[field] >= 0:
            out[name] = 1.0 / (1 + trace[field])
    checks = trace.get('checks') if isinstance(trace.get('checks'), dict) else {}
    held = [v for v in checks.values() if isinstance(v, bool)]
    if held:
        out['D'] = sum(held) / float(len(held))
    if escaped is not None:
        out['E'] = 1.0 if escaped == 0 else 0.5 if escaped == 1 else 0.0
    return out


def quality(parts, weights, only=None):
    """The weighted mean of the components present (of `only`, when given); None with none."""
    used = [(weights[c], v) for c, v in parts.items() if weights.get(c, 0) > 0 and (only is None or c in only)]
    return sum(w * v for w, v in used) / sum(w for w, _ in used) if used else None


def cost_of(trace):
    cost = trace.get('cost') if isinstance(trace.get('cost'), dict) else {}
    return dict((unit, cost[unit]) for unit in UNITS if is_number(cost.get(unit)) and cost[unit] >= 0)


def spread(values):
    """The median and the spread of a list of numbers; the interquartile range from 10 values up."""
    if not values:
        return None
    out = {'n': len(values), 'median': statistics.median(values), 'min': min(values), 'max': max(values)}
    if len(values) >= IQR_FROM:
        low, _, high = statistics.quantiles(values, n=4, method='inclusive')
        out['iqr'] = high - low
    return out


def band_of(values):
    """The noise band of an axis: the baseline's interquartile range, or half its range under 10 sessions."""
    s = spread(values)
    return s.get('iqr', (s['max'] - s['min']) / 2.0)


def unit_for(rows_a, rows_b, wanted):
    if wanted == 'none':
        return None
    for unit in ((wanted,) if wanted in UNITS else UNITS):
        if any(unit in r['cost'] for r in rows_a) and any(unit in r['cost'] for r in rows_b):
            return unit
    return None


def read_axis(delta, band, higher_is_better):
    if abs(delta) <= band:
        return 'equal'
    return 'better' if (delta > 0) == higher_is_better else 'worse'


def compare(base, cand, cfg):
    """One candidate against the baseline in one task kind: the two axes and the verdict the rule proposes."""
    weights = cfg['weights']
    shared = [c for c in COMPONENTS if weights.get(c, 0) > 0
              and any(c in r['parts'] for r in base) and any(c in r['parts'] for r in cand)]
    out = {'components': shared, 'axes': {}}
    q_base = [q for q in (quality(r['parts'], weights, shared) for r in base) if q is not None]
    q_cand = [q for q in (quality(r['parts'], weights, shared) for r in cand) if q is not None]
    out['sessions'] = {'baseline': len(q_base), 'candidate': len(q_cand)}
    if not shared:
        out.update(verdict='no evidence', why='no component in common')
        return out
    if min(len(q_base), len(q_cand)) < cfg['minimum']:
        out.update(verdict='no evidence', why='under the minimum of %d session(s)' % cfg['minimum'])
        return out
    readings = []
    delta, band = statistics.median(q_cand) - statistics.median(q_base), band_of(q_base)
    out['axes']['Q'] = {'baseline': statistics.median(q_base), 'candidate': statistics.median(q_cand), 'delta': delta,
                        'band': band, 'reads': read_axis(delta, band, True)}
    readings.append(out['axes']['Q']['reads'])
    unit = unit_for(base, cand, cfg['cost'])
    if unit:
        c_base = [r['cost'][unit] for r in base if unit in r['cost']]
        c_cand = [r['cost'][unit] for r in cand if unit in r['cost']]
        delta, band = statistics.median(c_cand) - statistics.median(c_base), band_of(c_base)
        out['axes']['C'] = {'unit': unit, 'baseline': statistics.median(c_base), 'candidate': statistics.median(c_cand),
                            'delta': delta, 'band': band, 'reads': read_axis(delta, band, False)}
        readings.append(out['axes']['C']['reads'])
    better, worse = 'better' in readings, 'worse' in readings
    if better and worse:
        out.update(verdict='trade-off', why='better on one axis, worse on the other')
    elif better:
        out.update(verdict='promote', why='the candidate dominates the baseline')
    elif worse:
        out.update(verdict='reject', why='the baseline dominates the candidate')
    else:
        out.update(verdict='no evidence', why='the difference sits inside the noise band')
    return out


def overall(verdicts):
    """One candidate over the task kinds it ran on: reject with one, promote with all, else trade-off, else none."""
    if 'reject' in verdicts:
        return 'reject'
    if verdicts and all(v == 'promote' for v in verdicts):
        return 'promote'
    return 'trade-off' if 'trade-off' in verdicts else 'no evidence'


def evaluate(traces, escaped, cfg):
    rows, unscored, loose = [], 0, 0
    for session, trace in traces.items():
        parts = components_of(trace, escaped.get(session))
        row = {'session': session, 'kind': trace.get('kind'), 'variant': trace.get('variant'), 'parts': parts,
               'Q': quality(parts, cfg['weights']), 'cost': cost_of(trace), 'outcome': trace.get('outcome')}
        rows.append(row)
        if row['Q'] is None:
            unscored += 1
        if not row['kind'] or not row['variant']:
            loose += 1
    kinds = {}
    for row in rows:
        if row['kind'] and row['variant']:
            kinds.setdefault(row['kind'], {}).setdefault(row['variant'], []).append(row)
    report = {'weights': cfg['weights'], 'minimum': cfg['minimum'], 'baseline': cfg['baseline'], 'config': cfg['source'],
              'traces': len(rows), 'unscored': unscored, 'ungrouped': loose, 'kinds': {}, 'proposed': {}, 'rows': rows}
    per_candidate = {}
    for kind in sorted(kinds):
        variants = kinds[kind]
        block = {'variants': {}, 'against_baseline': {}}
        for name in sorted(variants, key=lambda v: (v != cfg['baseline'], v)):
            group = variants[name]
            entry = {'sessions': len(group), 'Q': spread([r['Q'] for r in group if r['Q'] is not None]),
                     'components': dict((c, sum(1 for r in group if c in r['parts'])) for c in COMPONENTS
                                        if any(c in r['parts'] for r in group))}
            for unit in UNITS:
                values = [r['cost'][unit] for r in group if unit in r['cost']]
                if values:
                    entry.setdefault('C', {})[unit] = spread(values)
            block['variants'][name] = entry
            if name != cfg['baseline'] and cfg['baseline'] in variants:
                block['against_baseline'][name] = compare(variants[cfg['baseline']], group, cfg)
                per_candidate.setdefault(name, []).append(block['against_baseline'][name]['verdict'])
        report['kinds'][kind] = block
    report['proposed'] = dict((name, overall(verdicts)) for name, verdicts in sorted(per_candidate.items()))
    return report


def num(value, digits=2):
    if value is None:
        return '-'
    if isinstance(value, int) or float(value).is_integer() and abs(value) >= 10:
        return '%d' % value
    return '%.*f' % (digits, value)


def spread_text(s):
    if not s:
        return '-'
    text = '%s (%s - %s' % (num(s['median']), num(s['min']), num(s['max']))
    return text + (', IQR %s)' % num(s['iqr']) if 'iqr' in s else ')')


def axis_text(name, axis):
    sign = '+' if axis['delta'] >= 0 else '-'
    unit = ' %s' % axis['unit'] if axis.get('unit') else ''
    return '%s %s -> %s (%s%s%s), band %s: %s' % (name, num(axis['baseline']), num(axis['candidate']), sign,
                                                 num(abs(axis['delta'])), unit, num(axis['band']), axis['reads'])


def print_report(report, list_traces):
    weights = ' '.join('%s=%s' % (c, num(report['weights'][c])) for c in COMPONENTS)
    print('weights: %s - from %s; minimum %d session(s) per variant' % (weights, report['config'], report['minimum']))
    print('traces: %d, %d with no component to score, %d with no kind or no variant (in no comparison), '
          '%d line(s) that are not a trace' % (report['traces'], report['unscored'], report['ungrouped'], report['wrong']))
    for kind, block in report['kinds'].items():
        print('')
        print('task kind: %s' % kind)
        for name, entry in block['variants'].items():
            costs = '; '.join('C %s %s' % (unit, spread_text(s)) for unit, s in entry.get('C', {}).items()) or 'C -'
            parts = ', '.join('%s %d' % (c, n) for c, n in entry['components'].items()) or 'none'
            print('  %-12s %2d session(s)  Q %s; %s; components: %s' % (name, entry['sessions'], spread_text(entry['Q']),
                                                                    costs, parts))
        if report['baseline'] not in block['variants']:
            print('  no "%s" session of this kind: nothing to compare with' % report['baseline'])
        for name, result in block['against_baseline'].items():
            axes = '; '.join(axis_text(axis, result['axes'][axis]) for axis in ('Q', 'C') if axis in result['axes'])
            on = 'on %s' % ', '.join(result['components']) if result['components'] else 'no component in common'
            print('  %s against %s (%s; %d and %d session(s))%s' % (name, report['baseline'], on, result['sessions']['candidate'],
                                                                    result['sessions']['baseline'], ': ' + axes if axes else ''))
            print('    -> %s: %s' % (result['verdict'], result['why']))
    if report['proposed']:
        print('')
        print('proposed, for the owner to decide: ' + '; '.join('%s %s' % kv for kv in report['proposed'].items()))
    if list_traces:
        print('')
        print('traces, the worst first within a variant:')
        order = sorted(report['rows'], key=lambda r: (str(r['kind']), str(r['variant']), r['Q'] is None, r['Q'] or 0))
        for row in order:
            parts = ' '.join('%s %s' % (c, num(row['parts'][c])) for c in COMPONENTS if c in row['parts']) or 'no component'
            cost = ' '.join('%s %s' % (num(v), unit) for unit, v in row['cost'].items()) or 'no cost'
            print('  %s  %s / %s  Q %s  (%s)  %s' % (row['session'], row['kind'] or '-', row['variant'] or '-', num(row['Q']),
                                                  parts, cost))


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except (ValueError, OSError):
            pass
    ap = argparse.ArgumentParser(description='Score the traces of a case and read the front: a proposal, never a decision.')
    ap.add_argument('traces', help='the traces file (trace.py writes it)')
    ap.add_argument('--config', help='the owner\'s decision: weights, minimum, baseline, cost (default: %s beside the '
                                     'traces, when it is there)' % CONFIG_NAME)
    ap.add_argument('--traces', dest='list_traces', action='store_true', help='also list every scored trace')
    ap.add_argument('--json', action='store_true', help='everything as JSON on stdout')
    args = ap.parse_args(argv)
    if not os.path.isfile(args.traces):
        print('%s: not found' % args.traces)
        return 2
    config = args.config
    if not config:
        beside = os.path.join(os.path.dirname(os.path.abspath(args.traces)), CONFIG_NAME)
        config = beside if os.path.isfile(beside) else None
    elif not os.path.isfile(config):
        print('%s: not found' % config)
        return 2
    try:
        cfg = load_config(config)
    except (ValueError, OSError) as exc:
        print('configuration: %s' % exc)
        return 2
    traces, escaped, wrong = load(args.traces)
    report = evaluate(traces, escaped, cfg)
    report['wrong'] = wrong
    if args.json:
        print(json.dumps(report, ensure_ascii=True, indent=2))
    else:
        print_report(report, args.list_traces)
    return 0


if __name__ == '__main__':
    sys.exit(main())
