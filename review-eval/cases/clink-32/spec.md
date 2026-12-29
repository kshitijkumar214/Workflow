# Linked issue: Dark mode: follow the system theme (Android + shared)

## Problem Statement

Clink is light-only. A user whose phone is set to dark mode gets bright white screens at night, and a cold start can flash light before the app draws. The colours are 15 fixed constants plus about 18 hardcoded colour literals spread across screens, so there is no single place to define a second theme.

## Solution

Clink follows the system light/dark setting on Android. A theme wrapper at each app root supplies a colour palette with a light and a dark version, and every screen, sheet and toast reads colours from it. Starting the app in either theme shows no flash of the other, and switching the system theme while Clink is open re-themes it at once. Group colours keep their stored choice but render as a deep tint with a light letter in dark mode.

Visual reference: https://claude.ai/artifact/6PPtVo8TiHqcCdb3zbwhsA (boards 6a–6h; 6a is the token table, 6b–6h are example screens). The table below is the source of truth for values. If the artifact differs, the table wins until a human updates it.

| Token | Light | Dark | Used for |
|---|---|---|---|
| ScreenBg | #F6F5F1 | #131416 | Screen background |
| SheetBg (new) | #F6F5F1 | #18191C | Bottom sheets (one step above screen) |
| Surface | #FFFFFF | #1E1F23 | Cards, fields, dialogs |
| Raised (new) | #16181D | #2C2E34 | Snackbar and toasts |
| CardBorder | #E4E2DC | #2A2C31 | Card and list outlines |
| ControlBorder | #D6D3CB | #3A3D44 | Chips, inputs, outlined buttons |
| RowDivider | #ECEAE4 | #25272C | Dividers inside cards |
| Ink | #16181D | #EDECE8 | Primary text, icons, selected chip |
| Muted | #5B6070 | #9A9EAA | Secondary text and icons |
| TileBg | #E9E5DC | #26282D | Placeholder tiles |
| LinkTileBg | #EEEBE4 | #24262B | Link letter tile, preview area |
| TileText | #4A4F5C | #B4B8C2 | Letter on link tile, chip text |
| ChipBg | #F1EFEA | #26282D | Source chips on group cards |
| HandleColor | #C9C6BE | #4A4D55 | Sheet drag handle |
| Scrim | Ink · 45% | Black · 60% | Behind sheets and dialogs |
| Accent | #2F4BDB | #3D5AEB | Fills: Open, Save, unread dot |
| AccentText (new) | #2F4BDB | #9FB1FF | Accent as text, snackbar action |
| InboxCard (new) | #16181D | #1E2650 | Inbox banner on Library |
| InboxTile | #2A2D35 | #2B3570 | Icon tile in the banner |
| InboxSubtitle | #C9CCD4 | #B9C3F0 | Banner subtitle |
| DeleteRed | #B42318 | #F97066 | Delete text and icons (fill stays #B42318) |
| ErrorText | #C2410C | #FB923C | Inline errors |

Group colours (light tint → dark tint / letter): Blue #DDE3FA → #2A3158 / #C9D2FA · Peach #F6E3CF → #4A3523 / #F6D3AF · Mint #D5EEE7 → #1F4239 / #B5E3D6 · Lilac #ECE0F3 → #3D2D4A / #E1CCEE · Rose #F7DDE0 → #4A2A2F / #F5C6CC · Stone #E8E6DF → #34332F / #DAD7CE.

## User Stories

1. As a Clink user with my phone in dark mode, I want Clink to open dark, so that it doesn't blind me at night.
2. As a Clink user with my phone in light mode, I want Clink to stay as it looks today, so that nothing changes for me.
3. As a Clink user, I want the app to follow my system setting without any option to set, so that I don't manage a second setting.
4. As a Clink user, I want no flash of the wrong theme when the app starts, so that the app feels finished.
5. As a Clink user, I want the app to switch theme straight away when my phone switches (for example at sunset), so that I don't need to restart it.
6. As a Clink user, I want the Library, Group detail, Link details, Inbox, Search and first-run screens to be dark, so that no screen breaks the experience.
7. As a Clink user, I want bottom sheets (quick save, link options, move to group, new group, group options) to be one step lighter than the screen, so that I can tell what is on top.
8. As a Clink user, I want dialogs, toasts and the delete-group sheet to be dark and readable, so that important actions are clear at night.
9. As a Clink user, I want each group to keep its colour, shown as a deep tint with a light letter, so that I still recognise my groups.
10. As a Clink user, I want the Inbox banner to be a deep blue card and not a bright one, so that it doesn't glare at night.
11. As a Clink user, I want accent-coloured text (such as a toast action) to be a lighter blue in dark mode, so that I can read it.
12. As a Clink user, I want Delete and error text to be a lighter red/orange in dark mode, so that warnings are still noticeable.
13. As a Clink user sharing a link from another app, I want the quick-save sheet to match my system theme, so that it doesn't look out of place over a dark app.
14. As a Clink user, I want the status and navigation bar icons to be readable in both themes, so that I can see the clock and battery.
15. As the Clink developer, I want one place that defines every colour with a light and dark value, so that adding a screen can't forget dark mode.
16. As the Clink developer, I want screens to read colours from the theme and never check for dark mode themselves, so that the screens stay simple.
17. As the Clink developer, I want no hardcoded colours outside the palette, so that the palette is complete.
18. As the Clink developer, I want elements without a defined dark value to be listed for the designer, so that gaps are resolved in one place.
19. As the Clink developer, I want the shared theme to compile for iOS, so that the iOS follow-up only needs host-side work.

## Implementation Decisions

- **Platform:** Android and the shared module. The iOS host is a separate issue, but the shared code must keep building for the iOS targets.
- **Palette:** a `ClinkColors` palette with one light and one dark instance holds every token in the table. It is provided through a composition local, so call sites read it from the theme and never check for dark mode.
- **Theme wrapper:** a `ClinkTheme` wrapper picks the instance from the system setting and also provides the existing font families. It wraps the root of the main app and of the share-sheet capture UI. Typography and spacing tokens are out of scope.
- **Token migration:** the existing colour constants become palette fields. The tokens marked "new" are added. About 18 hardcoded colour literals outside the palette (Home screen, group picker sheet, link display) move into the palette, adding tokens where none fits. Test files are unaffected.
- **Group colours:** the stored choice is unchanged, with no data change or migration. Each group colour gets a dark tint and a dark letter colour, resolved when drawn.
- **Screens without a mockup:** every screen and sheet is themed from the same tokens, with no new visual design. If an element has no defined dark value, use the nearest existing token, record it in the decision log, and list it in the PR under "Needs designer". The human takes that list to the designer.
- **Android chrome:**
  - Replace the fixed light base theme with a day/night theme, so the window background is correct before the first frame.
  - Set the system bar icon style per theme.
  - The share-sheet activity follows the system theme too.
- **Live switching:** changing the system theme while the app is open re-themes it without a restart. The app must not lose its current screen state in the process.
- **Values:** the table above is final for this issue. Engineering may flag a problem with a value through the decision log, and a human decides.

## Testing Decisions

- A good test checks behaviour a user sees, not how the palette is built.
- No new automated tests. Colours and window themes have no seam that a unit test can reach cheaply, and a contrast-checking test was considered and declined. Existing tests must still pass.
- Acceptance is a manual pass on an Android device or emulator, in dark and light, over every screen and sheet:
  - the dark screens match boards 6b–6h
  - the light screens are unchanged from today
  - a cold start in each theme has no flash
  - switching the system theme while the app is open re-themes it at once
- The PR attaches before/after screenshots of each screen in both themes.

## Out of Scope

- iOS host work (separate issue)
- An in-app theme setting (Light / Dark / System)
- A contrast-checking test
- Typography and spacing tokens
- New visual design for screens that have no mockup
- Changes to stored group colours or data

## Further Notes

Decisions from the grilling session:

1. Android and shared code in this issue; iOS host work in its own issue.
2. The app follows the system setting only. A manual setting is a later issue.
3. Every screen and sheet gets dark mode. The 7 mockup boards are examples, not the full list.
4. Theming is a palette object with light and dark instances, provided once at each app root. Screens never branch on dark mode.
5. No colour literals outside the palette.
6. Group colours change at render time only. No data change.
7. The app must follow the system properly: no flash on start, and live switching.
8. The contrast unit test was skipped as not worth it now.
9. The 6a token values are final. The issue links the artifact and pastes the table.
10. Unknown dark equivalents use the nearest token and go on the "Needs designer" list; engineering does not stop for them.
11. Kept as one issue: it is one cross-cutting change, and splitting it would leave some screens dark and others light.

# PR description

This is the author's description. It is not the spec, but its claims are checked against the code.

Closes #30

## Summary

Implements system-following light/dark mode across the shared Compose UI and Android app, with no cold-start flash and live theme switching without losing screen or sheet state.

### Key Changes
- **Theme & Palette (`shared`)**:
  - Replaced `ClinkStyle.kt` with `ClinkTheme.kt` (`ClinkColors` with light & dark instances matching the 6a token table, `GroupSwatch`, `ClinkFonts`, and `ClinkTheme` providing `LocalClinkColors`, `LocalClinkFonts`, and `MaterialTheme`).
  - Wrapped both roots (`App` and `ShareSheet`) in `ClinkTheme`.
  - Migrated all screens, components, and all 6 bottom sheets (`ScreenBg` → `SheetBg`) to `ClinkTheme.colors` / `ClinkTheme.fonts`, removing all hardcoded `Color(...)` / `Color.*` literals outside `ClinkTheme.kt`.
  - Switched vector icons from `Image(...)` / `tint = Color.Unspecified` to explicitly tinted `Icon(...)` (including fixing the pre-existing white-on-white `ic_chevron_right` on `LinkDetailScreen` to `colors.muted`).
- **Draw-Time Group Colour Resolution**:
  - Updated `GroupCard`, `GroupHeader`, `InboxSuggestion`, and `PickerRow` (and their ViewModels & tests) to pass `GroupColour` instead of pre-resolved `Color`, resolving deep dark tints and light letters at draw time via `colors.groupSwatch(...)` with no stored data or schema changes.
- **Android Chrome & Live Switching (`androidApp`)**:
  - Added day/night `colors.xml` and `themes.xml` (`Theme.Clink` and translucent `Theme.Clink.Share`) so `windowBackground` matches `ScreenBg` (`#F6F5F1` light / `#131416` dark) before the first frame.
  - Added `android:configChanges="uiMode"` on `MainActivity` and `ShareActivity` so live system theme switches re-theme immediately without recreating activities or dropping open-sheet state.
  - Added `ComponentActivity.SystemBarsEffect(darkTheme)` (`SystemBars.kt`) to update status/navigation bar icon styles reactively in both activities.

## Needs Designer

Elements without a separate row in the 6a token table were mapped to semantic/nearest tokens in `ClinkColors` for designer review:
- **`onInk`** (`#FFFFFF` light / `#131416` dark) — used for selected `FilterChip` text (`GroupDetailScreen`) and the Welcome `StepCard` number badge (`HomeScreen`).
- **`snackbarAction`** (`#AFC0FF` light / `#9FB1FF` dark) — kept `#AFC0FF` in light mode on dark `Raised` (`#16181D`) `UndoSnackbar` to preserve light-mode contrast and appearance (while defining `accentText` `#2F4BDB` / `#9FB1FF` per the 6a table).
- **Unselected radio border** (`GroupPickerSheet`) — mapped `RadioBorder` (`#C9C6BE`) to `handleColor` (`#C9C6BE` light / `#4A4D55` dark).
- **Inbox suggestion button** (`InboxScreen`) — styled suggestion text and `ic_check` with `swatch.letter` on `swatch.background`.

## Verification

- [x] `bash gradlew :shared:testAndroidHostTest` — passed
- [x] `bash gradlew :androidApp:assembleDebug` — passed
- [x] `bash gradlew :shared:compileCommonMainKotlinMetadata` — passed *(native iOS compilation to be confirmed in CI on macOS)*
- [x] `bash gradlew :androidApp:lintDebug` — passed
- [x] Static check: zero `Color(...)` / `Color.*` literals outside `ClinkTheme.kt`, zero `Color.Unspecified`, zero `Image(` vector icons in `shared/src/commonMain`
- [ ] Manual pass on Android device/emulator (cold start in light/dark, live system theme toggle with open sheets, all screens/sheets, and before/after screenshots)

# Design review on the PR, before this code review

## Designer review: "Needs Designer" points

**1. `onInk`**: correct. Off-white chip with `#131416` text matches the dark Group detail mockup (15.6:1).

**2. `snackbarAction`**: correct. `#AFC0FF` on the light snackbar (10:1) and `#9FB1FF` on dark `raised` (6.6:1). Optional: the dark value equals `accentText`, so it can reference that token instead of repeating the hex.

**3. Unselected radio border: needs a change**

`handleColor` in dark mode (`#4A4D55`) on `surface` `#1E1F23` is only **1.95:1**. A control's outline needs at least 3:1 (WCAG 1.4.11), so the empty radio is hard to see. `DeleteGroupSheet`'s unselected radio has the same problem (it uses `controlBorder`, **1.5:1** in dark), and the two radios currently look different from each other.

Change:
- Add a `radioBorder` token to `ClinkColors`:

  | | Light | Dark | On `surface` |
  |---|---|---|---|
  | `radioBorder` | `#8A8E99` | `#6B6F7A` | 3.3:1 in both |

- Use it for the unselected radio in both `GroupPickerSheet` (replacing `handleColor`) and `DeleteGroupSheet` (replacing `controlBorder`).

Both values come from the Delete group mockups (light 4d, dark 6h). Light mode was already below 3:1 before this PR (`#C9C6BE` on white is 1.7:1). If you'd rather keep this PR to dark mode only, leave light at `#C9C6BE` and set just the dark value to `#6B6F7A`.

**4. Inbox suggestion button**: correct. `swatch.letter` on `swatch.background` matches the dark Inbox mockup (every group colour is ≥ 7.9:1).

**Optional:** the snackbar message uses `onFilled` (pure white). The palette intended `ink` (`#EDECE8`) in dark mode. Both are easy to read, so this is polish only.

---

Addressed the designer review points in `b353c39`:

- **`radioBorder`**: Added `radioBorder` (`#8A8E99` light / `#6B6F7A` dark, 3.3:1 on `surface` in both themes) to `ClinkColors` and wired it to the unselected radio outlines in both `GroupPickerSheet` (replacing `handleColor`) and `DeleteGroupSheet` (replacing `controlBorder`).
- **`onRaised` (optional polish)**: Added `onRaised` (`#FFFFFF` light / `#EDECE8` dark) to `ClinkColors` and updated `UndoSnackbar` message text in `HomeScreen` to use it.
- **`snackbarAction` dark value (optional polish)**: Shared `DarkAccentText = Color(0xFF9FB1FF)` between `accentText` and `snackbarAction` in `DarkClinkColors`.
- **`onInk` & Inbox suggestion button**: Kept as confirmed.

Re-verified `:shared:testAndroidHostTest`, `:androidApp:assembleDebug`, `:shared:compileCommonMainKotlinMetadata`, and `:androidApp:lintDebug` (all passing).
