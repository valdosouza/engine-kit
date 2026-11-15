# The route map

**Scope**: method

Companion of [the console-fill skill](../SKILL.md), sections 2, 6 and 8. The route map is a
file the case keeps beside its copy of the method (one per console): every screen in order,
every field, the key in the sheet that fills it, and the gate. The labels in it are the
ones expected on the date written at its top - **not guaranteed**: the walk finds fields by
label and stops when a label is gone.

## Shape

```markdown
# Route map - <console> - labels as of <YYYY-MM>

## A. <area> > <screen>

| Field on screen | Sheet key | Gate | Note |
|---|---|---|---|
| <label> | <key> | G1 | <cannot change later / optional / may not appear> |
```

Rules:

- One section per screen, in the order the walk saves them; the console's own setup
  checklist, when it has one, is the order to follow and the way to see what is done when
  resuming.
- Every field names its sheet key or says `-` (a declaration, a button).
- The gate column marks every stop: G1 (covered by the plan), G2, G3, G4.
- A last section, **Out of scope**, lists the areas the walk never opens.
- When a screen changed, the map is updated after the owner confirms the new answer, with
  the new date at the top.

## Worked example - an app store's console (fictional values)

The labels are generic; a case writes the ones its console shows.

### A. All apps > Create app

| Field | Sheet key | Gate | Note |
|---|---|---|---|
| App name | `listing.en-US.title` | G1 | |
| Default language | `app.default_language` | G1 | fixed later |
| App or game | `app.kind` | G1 | |
| Free or paid | `app.free` | G1 | free cannot become paid |
| Declarations: developer policies, export rules, the store's signing arrangement | - | **G2** | each summarised first |

### B. Policy > App content

| Section | Sheet key | Note |
|---|---|---|
| Privacy policy | `content.privacy_policy_url` | |
| App access | `content.app_access` | restricted -> instructions from the sheet; user name and password at **G3**; on an internal track, when the console lets it be left, leave the instructions and record it as pending |
| Ads | `content.ads` | |
| Content rating | `content.rating_questionnaire` | the questionnaire's submit is covered by G1 when every answer is in the sheet |
| Target audience | `content.target_audience` | |
| Data safety | `data-safety.yaml` | prefer the file import; read the summary back against the sheet |
| Other declarations the console lists (news, government, financial features, health) | `content.<name>` | some may not appear; a new one stops the walk |

### C. Store presence > Main listing

| Field | Sheet key |
|---|---|
| Name, short and full description | `listing.<language>.*` (the console's length limits) |
| Icon, feature graphic, phone screenshots | `graphics/` (file upload, in file-name order) |
| Category, contact details | `listing.category`, `listing.contact` |

### D. Testing > Internal test

1. Testers: create or select `release.testers_list`; save; copy the participation link to
   the run record.
2. Create a new release; if the console asks about its signing arrangement, the key in the
   secret store is the upload key only.
3. Upload the artifact; wait for processing; read back the version code and name.
4. Release name and notes from `release.notes["<version>"]`.
5. Save -> review the release -> read every error and warning, show them all.
6. **G4** -> start the rollout to the internal track.

### Out of scope

Account settings, billing and payments profile, users and permissions, API access, every
other app, the closed, open and production tracks, monetisation, pre-registration,
experiments.

## The same method in another console (fictional)

A cloud console's new project: the sheet holds the project name, region, the services to
enable and the budget alert; the route map has the creation screen (G1), the terms of a
service being enabled (G2), a service-account key - **created by the owner, never by the
agent, never downloaded into a repository** (G3) - and the first billable action (G4). The
ceiling is the configured, empty project; deploying into it is another procedure.
