# Linked issue: Private groups: store whether a group is private

Part of #35, and the first issue in its stack. The rest of the stack builds on it.

**Mockup:** no screen of its own. The rules are on the "Overview" board: [canvas](https://claude.ai/artifact/LG7VURXwqRrJriW8XJ8h1M)

## Problem Statement

Clink users want to keep some groups private, but Clink has nowhere to record that a group is private. Until it does, no screen can hide, unlock or mark a private group. Once a group is private, it must not quietly become public again because the user renamed it, updated the app, or deleted it and tapped Undo.

## Solution

Clink stores whether each group is private. A group can be created private, and an existing group can be switched to private or back. The setting survives renaming, recolouring, app upgrades, and delete followed by Undo. Groups that exist before the upgrade stay public and are otherwise unchanged.

This issue has no UI, and nothing in the app makes a group private yet, so users see no difference.

## User Stories

1. As a Clink user, I want a group I made private to still be private when I reopen the app, so that I don't have to set it again.
2. As a Clink user, I want to be able to create a group as private, so that it is never public, even briefly.
3. As a Clink user, I want to be able to make an existing group private, so that I don't have to recreate it and move its links.
4. As a Clink user, I want to be able to make a private group public again, so that the choice isn't permanent.
5. As a Clink user, I want switching privacy to leave the group's name, colour and links alone, so that only privacy changes.
6. As a Clink user, I want renaming or recolouring a private group to keep it private, so that an edit never exposes it.
7. As a Clink user, I want renaming or recolouring a public group to keep it public, so that it doesn't disappear unexpectedly.
8. As a Clink user, I want new groups to be public unless I ask for private, so that creating a group works as it does today.
9. As a Clink user updating from 1.0.0, I want all my groups to stay public with the same names, colours and links, so that the update changes nothing for me.
10. As a Clink user, I want Undo after deleting a private group to bring it back private, so that a mistaken delete doesn't expose it.
11. As a Clink user, I want that to hold whether I moved the links to the Inbox or deleted them, so that Undo is always safe.
12. As a Clink user, I want Undo after deleting a public group to bring it back public, so that Undo restores exactly what was there.
13. As the Clink developer, I want every reader of the live group list to see whether each group is private and be told when it changes, so that the later issues can build on it without touching storage.

## Implementation Decisions

- **Group model:** a group gains an "is private" yes/no value. Everything that reads the live group list gets it.
- **Schema change:** the groups table gains a non-null private flag that defaults to not private. It ships as a migration from schema version 2 (the 1.0.0 release) to version 3. Existing groups become public, and nothing else about them or their links changes.
- **Group store:**
  - Create accepts whether the group is private. The default is not private, so existing callers behave as before.
  - A new, separate operation sets a group's privacy on or off. It changes only privacy, and an unknown group id is a no-op, like the store's other writes.
  - Update (name and colour) does not take privacy and never changes it.
  - A privacy change shows up on the live group list.
- **Delete and Undo:** the snapshot returned by delete includes the group's privacy, and restore writes it back, in both delete modes. What happens to the links is unchanged.
- **Links:** links have no privacy of their own. A link is private only because its group is.
- **No filtering:** the group list still returns every group, private or not. Hiding is #37.

## Testing Decisions

- Tests check behaviour seen from outside: what the store returns and emits after an operation. They don't check internals.
- There is one seam, the group store, running real SQLDelight on an in-memory database as the existing group store tests do. The existing v1 → v2 migration test for saved links is the model for the migration test.
- Cases:
  - Create without specifying privacy gives a public group. Create as private gives a private one.
  - Switching privacy on and off changes only that group's privacy, and the live list emits again.
  - Switching privacy for an unknown id changes nothing.
  - Renaming and recolouring keeps privacy, for a private group and a public one.
  - Deleting a private group and restoring it gives a private group, in both delete modes. A public group comes back public.
  - Migrating a version 2 database that holds groups and links gives public groups with the same id, name, colour and created date, and unchanged links.
- Existing tests must still pass. There is no UI to check by hand.

## Out of Scope

- Any UI, including the Private switch (#39, #44, #45)
- Hiding private groups and their links, and the locked state (#37)
- Biometrics or PIN (#38)
- Encrypting the database, or leaving private groups out of phone backups
- Changing what happens to links when a group is deleted

## Further Notes

Decisions from the grilling session:

1. Storage covers both creating a group as private and switching an existing one, so #39, #44 and #45 only add UI.
2. Renaming and recolouring never change privacy. Only the separate privacy operation does.
3. Existing groups are treated as public on migration and are otherwise unchanged.
4. "Private" is a visibility rule inside Clink. The data stays unencrypted for now, and Android backup is on, so private groups can be included in phone backups. This is an accepted limit.
5. Deleting a private group with "Move links to Inbox" puts its links in the normal Inbox, where they are visible while locked. Undo puts them back in the private group. This is accepted here. Whether the delete sheet should warn about it is for #43.
6. The existing group store tests are the only test seam.
7. Kept as one issue: it is a single small storage change that can be reviewed on its own.

# PR description

This is the author's description. It is not the spec, but its claims are checked against the code.

# Private groups: store whether a group is private

Closes #36. Part of #35, first in its stack. Targets `35-private-groups`, not `main`.

## Summary

Clink now stores whether each group is private. There is no UI and nothing in the app makes a group private yet, so users see no difference.

- `LinkGroup` gains `isPrivate`, so every reader of the live group list gets it.
- `GroupStore.create` accepts `isPrivate` (default `false`, so existing callers are unchanged).
- New `GroupStore.setPrivate(id, isPrivate)` changes only privacy. An unknown id is a no-op. The live list emits on a change.
- `update` (name and colour) never changes privacy.
- Delete followed by Undo restores privacy, in both delete modes. What happens to the links is unchanged.
- The list is not filtered: private groups are still returned. Hiding them is #37.

## Schema change

Migration `2.sqm` (version 2 to 3) adds `GroupEntity.isPrivate INTEGER NOT NULL DEFAULT 0`. Existing groups become public; their other columns and all links are unchanged.

Only version 2 databases from 1.0.0 are supported. A database first created by a development build from before 2026-12-06 has no groups table (it was added without a migration), so this upgrade fails on it and the app needs a reinstall. Android 1.0.0 installs are not affected, because the app ID changed on 2026-12-08. Old iOS development installs are affected.

## Verification

Run locally on Linux (the repo has no CI):

- `sh ./gradlew :shared:testAndroidHostTest`: 282 tests, 0 failures, 0 errors, 0 skipped. `GroupStoreTest` has 6 new tests, including the version 2 to 3 migration on an in-memory database.
- `sh ./gradlew :shared:compileCommonMainKotlinMetadata`: successful.
- `sh ./gradlew :androidApp:assembleDebug`: successful.

Not verified:

- The iOS targets were not built or tested, and the migration was not run through the iOS driver (needs macOS).
- No upgrade of a real install on a device or emulator (install 1.0.0, add a group and a link, install this build over it), including an interrupted upgrade.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_012tCSnLQhonk3xLcH3Zormf
