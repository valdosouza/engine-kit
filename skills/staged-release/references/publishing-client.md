# The publishing client

**Scope**: method

Companion of [the staged-release skill](../SKILL.md), sections 1 and 6 to 9. The client is
a small script in the case's own tooling (never in the kit's skill folder) that talks to
the store's official publishing API. The kit holds its contract, not its code: the API,
its names and its authentication differ by store. Fictional item: `com.acme.orders`.

## Commands

```text
publish status   --item com.acme.orders
publish upload   --item com.acme.orders --artifact <file> --track internal --notes-file <notes.txt> --name "1.4.0 (12)" [--validate]
publish promote  --item com.acme.orders --from internal --to production --fraction 0.1 [--validate]
publish rollout  --item com.acme.orders --track production (--fraction 0.5 | --complete | --halt) [--validate]
```

| Command | Does | Refuses when |
|---|---|---|
| `status` | lists every track, its releases, state and fraction, and the highest version code | - |
| `upload` | uploads the artifact into an edit and sets it on the track (completed, or staged with `--fraction`, or as a draft while the item is still a draft) | the artifact is missing; its version code is not above the highest; notes over the limit |
| `promote` | sets the source track's newest **completed** release (codes, notes, name) on the target track | no completed release on the source track |
| `rollout` | changes the staged release on a track: a higher fraction, complete, or halt | no staged or halted release on the track; a fraction not above the current one or not below 1 |

Every command except `status` takes `--validate`.

## The edit transaction

The stores this fits change things through an **edit**:

1. open an edit for the item;
2. make the changes (upload, set the track's releases);
3. validate the edit;
4. commit it - or **discard** it.

`--validate` stops after step 3 and discards: the whole move is proven against the store
and nothing changes. Any error at any step discards the edit before the client exits, so a
failed run leaves no half-made change. Some stores need an extra flag at commit when the
change must not be sent for review automatically; the client exposes it and the owner sends
it for review in the console.

## Release states

| State | Meaning |
|---|---|
| completed | the whole audience of the track |
| staged (in progress) | a fraction of the audience, between 0 and 1 |
| halted | the staged release stopped; nobody new receives it |
| draft | created but not live; required while the item itself has never passed review |

## Secrets

- The credential (a service account or an API token) and the signing key live in the case's
  secret store, outside every repository; the path comes from an environment variable with
  a default the case sets.
- The client reads the credential, gets a short-lived token, and **never prints** the key,
  the token or the credential's content - only the path and whether the file exists.
- A missing or incomplete credential makes the client say exactly what the owner must do
  (create it in the provider's console, grant it release permission on the item, save it in
  the secret store) and exit. It never tries another way in.
- API errors are printed as status code and message, with the edit id masked.

## One-time prerequisites (per account, owner's work)

- The publishing API enabled for the account in the provider's console.
- A service credential created and saved in the secret store.
- The credential granted, in the store's users and permissions, the right to release on the
  tracks it will use.
- The item exists and has had its first submit ([`console-fill`](../../console-fill/SKILL.md)).

All four are the owner's; the agent lists what is missing and stops.
