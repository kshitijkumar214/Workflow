# Linked issue: Private groups: make, unlock, use and lock private groups

Part of #35. Replaces #39–#47. Builds on #36 and #37 (merged into `35-private-groups`) and needs #38 (PR #50) merged there first.

**Mockup:** [Clink private groups — UI](https://claude.ai/artifact/LG7VURXwqRrJriW8XJ8h1M). Light screens are on the left and dark ones on the right. Where the mockup and this issue differ, this issue wins; the differences are listed in Further Notes.

## Problem Statement

Clink can store that a group is private, hide private groups while locked, and ask the phone to confirm its owner. None of that is reachable yet: there is no way to make a group private, open private groups, save links into them, or lock them again. People who want to keep some links out of sight still can't.

## Solution

A group can be made private from its options, or created private. While Clink is locked, private groups don't appear. Pulling down on Home and confirming with the phone's fingerprint, face or screen lock unlocks the whole app. Home then shows a Private section, and private groups work like any other, marked with an incognito icon. Clink locks again when the user taps Lock now or leaves.

From another app's share sheet, private groups can be unlocked for that one save only.

## User Stories

**Making a group private**
1. As a Clink user, I want a Private switch in a group's options, so that I can hide a group I already have.
2. As a Clink user, I want to confirm it's me before a group becomes private, so that nobody else can hide my groups.
3. As a Clink user, I want cancelling the check to leave the group and the open sheet as they were, so that I can change my mind.
4. As a Clink user, I want to land on Home with the group in the Private section, so that I see what happened.
5. As a Clink user, I want a message telling me how to open the group later, so that I don't lose it.
6. As a Clink user, I want a Private switch when creating a group, so that it is never public.
7. As a Clink user, I want the check to come when I tap "Create private group", so that I can fill in the details first.
8. As a Clink user, I want my new private group to open straight away, so that creating it works as it does today.
9. As a Clink user with no screen lock, I want Clink to explain that I need one and take me to the phone's settings, so that I know what to do.
10. As a Clink user sent to settings while creating a group, I want what I typed kept, so that I don't start over.

**Unlocking**

11. As a Clink user, I want to pull down on Home and confirm it's me, so that I can open my private groups.
12. As a Clink user, I want to see when letting go will unlock, and to be able to scroll back to cancel, so that I don't unlock by accident.
13. As a Clink user with only private groups, I want the pull to work on the welcome screen, so that I can still reach them.
14. As a Clink user looking at search results, I want to pull down there and keep my search, so that private results are added.
15. As a Clink user without private groups, I want pulling down to do nothing, so that I never meet a feature I don't use.
16. As a Clink user, I want one successful check to unlock all of Clink, so that I'm not asked again for each action.
17. As a Clink user who removed the phone's screen lock, I want pulling down to tell me to set one up, so that I'm not stuck.
18. As a TalkBack user, I want an "Unlock private groups" action, so that I don't need the pull gesture.

**While unlocked**

19. As a Clink user, I want an Unlocked bar on Home, so that I know private groups are showing.
20. As a Clink user, I want private groups in their own section above the others, so that I can find them.
21. As a Clink user, I want empty sections hidden, so that Home has no blank headings.
22. As a Clink user, I want search to include private links, so that I can find anything I saved.
23. As a Clink user, I want the incognito icon wherever a private group's name appears, so that I can tell it from a public group with the same name.
24. As a screen reader user, I want that icon announced as "Private", so that I get the same information.
25. As a Clink user, I want private groups to work like any other, so that there is nothing new to learn.
26. As a Clink user deleting a private group, I want to know that links moved to the Inbox will be visible, so that I don't expose them by accident.

**Turning Private off**

27. As a Clink user, I want to turn Private off in one tap, so that a group can go back to normal.
28. As a Clink user, I want Undo after that, so that a mistaken tap doesn't expose the group.

**Locking**

29. As a Clink user, I want a Lock now button, so that I can hide private groups before handing over my phone.
30. As a Clink user, I want Clink to lock when I leave it or the screen turns off, so that I don't have to remember.
31. As a Clink user, I want Clink to stay unlocked for a few minutes when it opened the other app, so that I can read several private links in a row.
32. As a Clink user, I want locking to show no message, so that nobody learns private groups exist.
33. As a Clink user, I want typing my PIN not to count as leaving, so that Clink doesn't lock right after unlocking.

**Saving and moving links**

34. As a Clink user sharing from another app, I want one locked chip for private groups, so that I can save there without their names showing.
35. As a Clink user, I want unlocking in the share sheet to cover only that save, so that Clink itself stays locked.
36. As a Clink user, I want the sheet, my note and the link to survive the check, so that I don't have to share again.
37. As a Clink user who unlocked in the share sheet, I want to see if the link is already in a private group, so that I keep its note and read status.
38. As a Clink user, I want a locked row in Move to group, so that I can move a link to a private group.
39. As a Clink user moving a link from its own page, I want to stay on that page, so that I don't lose my place.

## Implementation Decisions

**Unlocking**
- Any successful check inside Clink switches the app-wide state from #37 to unlocked: pulling down, turning Private on, creating a private group, or unlocking in Move to group. While unlocked, nothing asks again.
- The share sheet is the exception. Its unlock lasts until that sheet closes and doesn't change the app-wide state.
- Only a yes from the shared check in #38 unlocks. On a no, nothing changes and the open sheet stays.
- The pull works on Home when it is scrolled to the top: the normal list, search results and the welcome screen. It does nothing while unlocked or with no private groups.
- The TalkBack action is on the "Clink" title, only while locked with at least one private group.

**No screen lock on the phone**
- Anything that would need the check shows the setup sheet instead: both switches, the pull and its TalkBack action, the share sheet chip and the Move to group row. The two switches show it as soon as they are turned on, and stay off.

**Locking**
- Lock now locks at once. So does leaving Clink, unless Clink opened the other app (opening or sharing a link).
- In that case Clink stays unlocked for up to 5 minutes. If the user isn't back by then, it locks. The screen turning off always locks.
- During those 5 minutes the share sheet also counts as unlocked. Sharing doesn't restart the 5 minutes.
- The phone's own check, including a separate PIN screen, is not leaving Clink.
- No message is shown. Open screens, half-typed notes and Undo offers behave on locking as built in #37.

**Turning Private on and off**
- On: goes to Home, now unlocked. A long toast says "[name] is private. Pull down on Home to open it."
- Creating a private group shows the same toast, and the new group opens as usual. While the switch is on, the button reads "Create private group".
- Off: one tap, no check. Goes to Home with "[name] is back on Home" and Undo.
- That Undo works like the one for a deleted group: about 10 seconds, gone when the user leaves Home or Clink locks. It makes the group private again with no check. If it goes away, the group stays public.

**Unlocked Home**
- Incognito icon by the title, and a bar under search: "Unlocked · locks when you leave Clink" with "Lock now". The search hint is "Search all links, private too".
- Order: Inbox, Private, Groups. A section with no groups is hidden. Private groups are sorted like the others.
- The bar stays until Clink locks, even if no private groups are left.

**Incognito icon**
- Shown wherever a private group's name appears: group page, group options, search results, Move to group, share sheet chips, Inbox suggestions and the link page. Icon only, with "Private" as its screen reader label.

**Share sheet and Move to group**
- While locked, one locked chip or row shows if there is at least one private group, with no names and no count. The chip shows even if there are no public groups.
- Once unlocked, private groups take its place.
- After unlocking in the share sheet, a link already in a private group is treated like one in a public group: "Already saved in [name]", with its note and read status kept.
- Moving a link to a private group from the link's page leaves that page open.
- The share sheet's screen currently closes when another screen opens over it, and can't show the check from #38. Both need to change (see the known limits in PR #50).

**Deleting a private group**
- The "Move links to Inbox" option says "Only the group goes. Its links will show in the Inbox, even while locked."

**Wording**
- Setup sheet: "Set up a screen lock first" / "Private groups open with your phone's fingerprint, face or screen lock. Add a screen lock in your phone's settings, then come back." Buttons: "Open phone settings", "Not now".
- Switch in group options, off: "Hide it from Home · open it with your fingerprint, face or screen lock"
- Switch in group options, on, and the switch in New group: "Hidden from Home · opens with your fingerprint, face or screen lock"

**Delivery**
- The whole feature ships in one go, as a set of stacked PRs on the shared feature branch `35-private-groups`. That branch merges to `main` only when everything in this issue is done, so nothing goes live before then.
- Engineering decides how to split the work and in what order.
- A PR only needs to get its own part right. It may leave the feature incomplete in between, for example private groups that are still visible somewhere, or that can't be opened yet. It doesn't need temporary guards or feature flags for that; its description should say what is left for later PRs.

## Testing Decisions

- Tests check what a screen shows or does, not how it works inside.
- The main seam is the existing one: view models with fake stores, plus a fake of the check from #38 that can answer yes, no or not set up.
- There is one new seam, the locking rules: tests report leaving, returning and the screen turning off, and control the clock.
- Key cases:
  - Each in-app action unlocks on a yes and changes nothing on a no. None asks while unlocked.
  - With no screen lock, each action shows the setup sheet and never asks.
  - Unlocking in the share sheet leaves the app locked, and ends with the sheet.
  - Leaving locks at once. After opening a link, returning within 5 minutes stays unlocked and returning later is locked. The screen turning off always locks. The PIN screen doesn't lock.
  - The pull does nothing while unlocked or with no private groups.
  - Undo after turning Private off restores it, and disappears on locking.
  - The locked chip and row show only while locked with a private group.
- Existing tests must still pass.
- Check by hand on an emulator, with a fingerprint, with a screen lock only, with no screen lock, and on Android 10 or older:
  - the real prompt, the PIN screen and the settings button (carried over from #38)
  - the pull gesture and the TalkBack action
  - the share sheet and its link surviving the check
  - going to a fresh Home when Clink locks on a private screen (carried over from #37)

## Out of Scope

- Hiding Clink's picture in recent apps, and blocking screenshots
- Special handling for iOS. The check there always answers "not set up", so the switches open the setup sheet, and its settings button does nothing.
- Encrypting private data, or a PIN of Clink's own
- The "Sort" menu shown in the mockup

## Further Notes

Decisions from the grilling session:

1. One check unlocks the whole app. This replaces "for this move only" in the mockup and #47.
2. Reading several private links in a row matters more than locking the moment a link opens, hence the 5 minutes. Accepted limit: someone holding the phone in that time can return to an unlocked Clink. The bar's text stays simple and doesn't mention it.
3. No lock message, because the next person to open Clink would learn that private groups exist. The mockup shows one.
4. The pull, the locked chip and row, and the setup sheet do reveal that private groups exist. This is accepted, because the owner couldn't use them otherwise. "No hints" still holds for Home, search and Inbox.
5. The message after making a group private is an ordinary long toast, not the mockup's snackbar with "Got it".
6. A screen lock alone is enough, so the mockup's fingerprint or face wording is replaced.
7. Accepted limit: recent apps can still show a private screen after Clink locks.
8. #39–#47 are combined because the unlock rule cuts across most of them, and engineering wants the whole feature at once.

# PR description

This is the author's description. It is not the spec, but its claims are checked against the code.

# Turn Private on and off from group options

Part of #51. Third of six stacked PRs, based on #53 (`51-2-home-unlock`).

## What changes

- Group options has a "Private" switch.
- Turning it on asks the phone to confirm its owner (not if Clink is already unlocked), then lands on the unlocked Home with a long message: "[name] is private. Pull down on Home to open it." A refused check changes nothing and leaves the sheet open. With no screen lock, the setup sheet opens instead.
- Turning it off takes one tap with no check, and lands on Home with "[name] is back on Home" and Undo. Undo makes the group private again with no check. If Undo goes away (timeout, leaving Home, or Clink locking), the group stays public.
- A private group's page and options show the incognito icon.
- Deleting a private group says, under "Move links to Inbox": "Only the group goes. Its links will show in the Inbox, even while locked."
- `DeletedGroupHolder` is renamed to `GroupUndoHolder` and now holds either a delete or a "made public" change. The delete Undo tests change only for the new types.
- `App` takes a `showLongMessage` callback. Android shows a long toast; iOS uses the same alert as for short messages.

## Verification

- `bash ./gradlew :shared:testAndroidHostTest :androidApp:assembleDebug :androidApp:lintDebug` passed: 427 tests, 0 failures.
- Not checked: anything on a device or emulator. The iOS build, which this PR changes (`MainViewController.kt`), can't be compiled on Linux.

## Left for later PRs

Creating a private group (the switch in New group), the incognito icon on the link page, link options and Inbox suggestions, Move to group, and the share sheet.

## Hand checks this adds

Done once on the last PR of the stack. On Android 11+ and on Android 10 or older; with a fingerprint, with a screen lock only, and with none:

- Group options switch: the prompt, the PIN screen and the settings button. After a PIN, Clink stays unlocked, the message shows and Home opens.
- Turn Private off: Home with Undo; Undo; let it time out.
- Lock while on a private group's page, return: fresh Home.
- Delete a private group and read the "Move links to Inbox" text.
- The switch and the incognito icon in light and dark.

Optional early check of the screen-off rule, possible from this PR on: unlock, open a private link, wait a minute or two, turn the screen off and on, return. Clink should be locked.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_012tCSnKNDDb7yZLBfzefckw
