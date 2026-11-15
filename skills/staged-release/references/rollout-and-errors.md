# Rollout stages, the brake and known errors

**Scope**: method

Companion of [the staged-release skill](../SKILL.md), sections 6 to 9. Fictional item
`com.acme.orders`, version `1.4.0 (12)`.

## The stages

| Stage | Command | Released by | Before it |
|---|---|---|---|
| internal | `upload --track internal` | the request | validate-only |
| closed / open test | `promote --from internal --to <track>` | the owner's yes | version, testers, notes shown |
| production 10% | `promote --to production --fraction 0.1` | the release word | the delivery gates green; version, notes, fraction shown |
| production 50% | `rollout --fraction 0.5` | the release word | the owner's health look since 10% |
| production 100% | `rollout --complete` | the release word | the owner's health look since 50% |
| halt | `rollout --halt` | the owner's request | nothing - the brake is immediate |

Every stage except the halt runs validate-only first, then the real run, then `status`.

## The health look between stages

Asked of the owner, recorded with the answer, before each raise:

- the crash reporting service for the item: crash-free users, new crash clusters in this
  version;
- the store's own quality metrics for the version (crash and not-responding rates against
  the store's thresholds);
- support channels: new complaints since the last stage;
- how long the stage has been open (the case sets a minimum, for example one day at 10%).

A worse signal means no raise: hold, or halt.

## The brake

- `rollout --halt` on the owner's request: users who have the version keep it, nobody new
  receives it.
- After a halt: a fixed version goes through the whole flow again (state, clean tree, +1,
  notes, build, validate, upload) and replaces the halted one; or, when the signal was a
  false alarm, the owner resumes with `rollout --fraction`.
- The halt is never queued behind another task.

## Known errors

The messages are paraphrased; each store words them its own way.

| The API says | Meaning | Do |
|---|---|---|
| only draft releases may be created on a draft item | the item has never passed review | repeat as a draft and finish the first submit in the console ([`console-fill`](../../console-fill/SKILL.md)) |
| changes cannot be sent for review automatically | the item needs a manual send | repeat with the no-review flag; the owner sends it for review in the console |
| version code already used | a lower or equal build number | raise the build number, build again |
| 401 / 403 | the credential lacks permission on the item, or the API is off | the owner fixes it in the store's users and permissions or the provider's console |
| item not found | wrong identifier, or the item is not in this account | check the identifier against the sheet and the build |
| fraction must be greater than the current one | a raise below or at the current stage | read `status`, choose the next stage |
