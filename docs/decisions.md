# Decision log

Decisions made after the [architecture document](architecture.md). Where the two differ,
this log wins.

## 2026-12-26: Sharing turns on when the person accepts the invite

**Decision.** An invited person starts as pending with sharing off. When they accept the
invite themselves, they become active and sharing turns on in the same step. A person who
creates a group counts as having accepted.

**Why.** The architecture document has sharing on by default. If an admin could add someone
directly, that person's location would be shared before they agreed to it.

**Alternatives.** Off until switched on by hand (safest, one extra tap); on for everyone
(shares without consent).

**What enforces it.**
- The database refuses sharing on any membership that is not active, and new memberships
  start with sharing off.
- The backend (Phase 3) must let only the invited person accept. The database cannot check
  who is asking.

**Consequence.** Adding a member always means inviting them. The API needs an "accept
invite" action, which the architecture document does not list yet.

## 2026-12-26: Table changes from the original proposal

| Change | Why |
|---|---|
| A latest location is identified by its membership, with no ID of its own | There is never more than one per membership |
| One owner per group, enforced by the database | Two owners would make permissions unclear |
| "Created by" is history only; the role decides power | Avoids two answers to "who is in charge?" |
| Emails ignore upper and lower case | `Ali@x.com` and `ali@x.com` are the same person |
| Impossible coordinates and accuracies are refused | Catches client bugs early |
| Joined date is empty while an invite is pending | It records joining, not inviting |
| Extra index for "which groups is this user in?" | Every location update asks this |

## 2026-12-26: Rules the backend must follow

The database does not enforce these, so the code in the named phase has to. Each problem
was reproduced in a throwaway PostgreSQL.

1. **Turning sharing off must win (Phase 4).** An update being saved while sharing is
   switched off would still store the location. Saving a location must lock the membership
   first. Switching off must update the membership, then delete the location, in one
   transaction.
2. **Removing a member deletes their location (Phase 3).** The database already insists that
   sharing is turned off at the same time. Without the delete, an old location could come
   back if they rejoin.
3. **Older readings never replace newer ones (Phase 4).** The client must send the time of
   each reading, which the sample message in the architecture document leaves out.

## 2026-12-26: Tools

- **The PostgreSQL 18 already installed locally**, not a Docker container: nothing extra to
  run. The cost is that a new machine needs PostgreSQL installed.
- **Alembic** for database changes: it keeps numbered, repeatable steps, so tables can
  change later without being rebuilt. It is the standard companion to SQLAlchemy.
- **A separate database for tests**, because the tests wipe it.

## Still open

- Sign-in method.
- What owners and admins can each do, and what happens when an owner leaves.
- Account deletion. For now, a user who created a group cannot be deleted.
- How long a location is kept when it stops updating.
- A phone clock set in the future would block that phone's later readings under rule 3.
  Needs a limit in Phase 4.
- Open items 6 to 9 in section 14 of the architecture document.
