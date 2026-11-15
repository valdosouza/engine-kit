# The sheet, the pre-flight and the run record

**Scope**: method

Companion of [the console-fill skill](../SKILL.md), sections 1, 2 and 9. Fictional values:
an `acme-orders` mobile app listed in an app store. The shape fits any console: the keys
change, the rules do not.

## The sheet

Versioned beside the item's code, reviewed like code, never holding a secret.

```text
apps/acme-orders/store/
  sheet.yaml            the listing, the content answers, the release block
  data-safety.yaml      the data-collection questionnaire, answer by answer
  graphics/             icon, feature image, screenshots (named in display order)
  README.md             what each file is, the open items, where the secrets live (by name only)
```

```yaml
# sheet.yaml - DRAFT: every line marked REVIEW waits for the owner
app:
  identifier: com.acme.orders
  default_language: en-US
  kind: app                      # app | game
  free: true                     # cannot become paid later
listing:
  en-US:
    title: Acme Orders           # REVIEW
    short_description: Track the orders of your shop.
    full_description: |
      ...
  category: Business             # REVIEW
  contact:
    email: support@acme.example  # REVIEW
content:
  privacy_policy_url: https://acme.example/privacy   # REVIEW
  app_access: restricted         # instructions below; the password is never here
  ads: false
  rating_questionnaire: { ... }
  target_audience: [18+]
release:
  initial_track: internal
  testers_list: acme-internal    # REVIEW
  notes:
    "1.0.0+2": First internal build.
```

Rules:

- **The open-item marker** is one fixed word (`REVIEW` here) on every value the owner has
  not confirmed. A header line that explains the marker is not counted.
- **Secrets are referenced, never written**: the README names the secret-store file a gate
  needs ("reviewer account: in the secret store, `<item>/reviewer`"), never its content.
- A value the console fixes forever (free vs paid, default language, identifier) carries a
  comment saying so - the owner reads it at G1.
- Graphics are named in display order (`phone/01-home.png`, `phone/02-orders.png`).

## The pre-flight

A script in the case's own tooling, standard library only, run isolated, that **never
prints a secret** (only whether a file exists). One line per check, a non-zero exit on any
`FAIL`.

| Check | `FAIL` when |
|---|---|
| Open-item markers | any marker left in any sheet file |
| Graphics | a required graphic is missing, off the required pixel size, over the size limit; screenshots outside the count, aspect-ratio or resolution limits the console states |
| Artifact | the file to upload is missing; its signature does not verify; it is signed with a development key |
| Identifier | the sheet, the build configuration and any service configuration disagree |
| Version | the artifact's version is not the one the release block names |
| Secret store | a file a gate needs is absent (existence only; a file needed only for a wider track is checked only when the initial track needs it) |
| URLs | a URL the console asks for does not answer with success over HTTPS |

Output shape:

```text
OK     sheet.yaml - no REVIEW
FAIL   data-safety.yaml - 3 REVIEW: line 12, line 30, line 31
OK     icon 512x512
FAIL   screenshots - 1 (needs 2-8)
OK     artifact - signed with the release key; version 1.0.0+2
OK     identifier - com.acme.orders
FAIL   privacy policy - https://acme.example/privacy -> 404
```

The limits (sizes, counts, ratios) are the console's current published rules; the case
writes them into its script from the console's own documentation and dates them.

## The run record

`store/setup-<YYYY-MM-DD>.md` beside the sheet, written at hand-back, no secret:

```markdown
# Console setup - acme-orders - 2026-11-20

**Scope**: <the case's scope>

| Screen | State | Read back |
|---|---|---|
| Create app | saved (G2 yes at 10:12) | name, language, free - match |
| Privacy policy | saved | URL matches |
| Data safety | imported from file | summary matches data-safety.yaml |
| Internal test - release 1.0.0+2 | launched (G4 yes at 11:40) | version code 2 |

Console warnings: <each, literally>.
Pending: <what the owner still has to do, and where>.
Test link: <the participation link the console shows>.
```
