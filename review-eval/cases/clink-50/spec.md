# Linked issue: Private groups: confirm identity with the phone's biometrics or PIN

Part of #35. Follows #37, which adds the locked state.

**Mockup:** row 1, "Confirm it's you"; row 3, "Biometric prompt" and "Not recognised" — [canvas](https://claude.ai/artifact/LG7VURXwqRrJriW8XJ8h1M). It shows the flow, not the exact look: Android draws the prompt, and the text is the one given below.

## Problem Statement

Private groups must stay hidden from someone who is holding the owner's unlocked phone. Clink can't yet check that the person holding the phone is its owner, so there is no safe way to make a group private or open it again. Several later issues need the same check. If each built its own, they could behave differently, and one weak check would expose the private groups.

## Solution

Clink has one shared way to:

1. ask the phone to confirm its owner, and get back a yes or no
2. find out whether the phone is set up to do that
3. open the phone's settings so the user can set it up

The phone's own prompt does the asking. Anything the phone accepts as proof of its owner is enough: fingerprint, face, or the screen lock (PIN, pattern or password).

No screen uses this yet, so users see no difference. The first to use it is #39.

## User Stories

1. As a Clink user, I want to confirm it's me with my fingerprint or face, so that opening private groups is quick.
2. As a Clink user, I want to use my PIN, pattern or password instead, so that I can still get in when my fingerprint or face doesn't work.
3. As a Clink user with a screen lock but no fingerprint or face set up, I want the check to work for me too, so that I can use private groups.
4. As a Clink user, I want to see my phone's own prompt, so that I recognise it and know Clink never sees my fingerprint, face or PIN.
5. As a Clink user, I want the prompt to say the same thing every time, so that I know what I'm being asked.
6. As a Clink user, I want to try again when my finger or face isn't recognised, so that one bad attempt doesn't stop me.
7. As a Clink user, I want cancelling the prompt to leave everything as it was, so that I can change my mind.
8. As a Clink user, I want a prompt that times out or is interrupted to count as a no, so that private groups never open by accident.
9. As a Clink user, I want a double tap to show only one prompt, so that I'm not asked twice.
10. As a Clink user, I want every check to ask again, so that someone who picks up my phone just after I confirmed can't use that.
11. As a Clink user with no screen lock, I want Clink to know that before it asks, so that it can explain what to do instead of doing nothing.
12. As a Clink user with no screen lock, I want to go straight to the right phone settings, so that I don't have to look for them.
13. As a Clink user who has just set up a screen lock, I want Clink to notice when I try again, so that I don't have to restart it.
14. As a Clink user who removed the screen lock after making groups private, I want those groups to stay hidden with their links kept, so that nothing opens without a check and nothing is lost.
15. As a Clink user on iOS, I want private groups not to open without a real check, so that they are never less protected there.
16. As the Clink developer, I want one check that every screen shares and that tests can replace, so that later issues only decide what to do with the answer.

## Implementation Decisions

- **One shared check:** shared code gets one component with the three abilities above. Each platform supplies its own version, as link actions do today.
- **Yes or no:** only a success reported by the phone is a yes. Cancelling, going back, a timeout, too many attempts, an interruption and any error are all a no.
- **A failed attempt is not an answer:** when a finger or face isn't recognised, Android keeps its prompt open. Clink keeps waiting.
- **No messages from Clink:** Android's prompt handles retries and explains failures.
- **Default prompt behaviour:** Clink doesn't change or work around how Android's prompt behaves. For example, some phones ask for a "Confirm" tap after recognising a face.
- **Prompt text:** the same for every action and Android version. Title: "Confirm it's you". Line below: "Use your fingerprint, face or screen lock".
- **Always asks:** the check never reuses an earlier yes. Skipping it while private groups are unlocked is up to the screen.
- **One at a time:** a second request while a prompt is open doesn't show another prompt.
- **Set up or not:** a phone is set up if it has any screen lock. It is read fresh each time, not remembered, and shows nothing to the user.
- **Phone settings:** opens Android's setup screen on Android 11 and later. On older versions, opens the closest screen lock or security page, or the main settings if there is none.
- **Android versions:** works on every version Clink supports, from Android 7. Android 10 and older need a different way to check for a screen lock, and don't support every combination of fingerprint, face and screen lock.
- **iOS:** always answers "not set up", and asking always gives a no.

## Testing Decisions

- Tests check the answer a screen gets, not how Android is called.
- There is one new seam: the shared check. Its tests fake what Android reports. Later view-model tests replace the whole check with a fake, as they do with the stores and link actions today.
- Cases:
  - Success gives a yes.
  - Cancel, timeout, too many attempts and any other error each give a no.
  - A failed attempt gives no answer, and a success after it gives a yes.
  - A second request while a prompt is open doesn't show another.
  - An earlier yes isn't reused.
  - Any screen lock means set up, with or without a fingerprint or face. No screen lock means not set up. A change is picked up the next time it is asked.
- Existing tests must still pass.
- Automated tests can't cover Android's real prompt or settings pages. No screen opens them yet, so they are checked by hand on an emulator with #39: with a fingerprint, with a screen lock only, with no screen lock, and on an older Android version.

## Out of Scope

- Any screen that uses the check, including the "set up a screen lock first" sheet (#39)
- Unlocking private groups and keeping them unlocked (#40), and locking again (#42)
- A real check on iOS
- A password or PIN of Clink's own
- Encrypting private data

## Further Notes

Decisions from the grilling session:

1. Any proof the phone accepts from its owner is enough. A screen lock alone counts as set up, although the mockup says only a fingerprint or face does.
2. Clink uses the phone's prompt instead of the sheet in the mockup, so it needs only a yes or no.
3. Android doesn't offer to set up a screen lock by itself. It only reports that there isn't one, so Clink checks first and shows its own sheet (#39).
4. While private groups are unlocked, no check is needed. While they are locked, every action that needs one asks again.
5. The prompt text is generic, not written per action as in the mockup.
6. Accepted limit: if a phone has no screen lock, anyone holding it could set a new PIN and use it to open private groups.
7. Kept as one issue: #39 needs the check and the setup answer together, and both must agree on what counts as set up.

Android docs: [showing the prompt](https://developer.android.com/identity/sign-in/biometric-auth), [errors](https://developer.android.com/reference/androidx/biometric/BiometricPrompt)

# PR description

This is the author's description. It is not the spec, but its claims are checked against the code.

Closes #38. Part of #35.

## Summary

Adds a shared `IdentityVerifier` component so later private-groups screens (#39+) can confirm the phone's owner via the OS prompt, check whether a screen lock is set up, and open device lock/biometric settings without duplicating auth logic. No screen uses it yet, so user-visible behavior is unchanged.

- **Shared contract (`commonMain`):** `IdentityVerifier` in `org.example.clink.core.auth` with `isSetUp(): Boolean`, `suspend fun confirm(): Boolean`, and `openSettings()`. Injected via `AppContainer.identityVerifier` across all 3 call sites (`ClinkApplication`, `AppAndroidPreview`, `MainViewController`).
- **Android implementation (`androidMain`):**
  - `AndroidIdentityVerifier` owns the fixed prompt copy (`"Confirm it's you"` / `"Use your fingerprint, face or screen lock"`), allowed authenticators (`BIOMETRIC_WEAK or DEVICE_CREDENTIAL`), API-level setup check (`BiometricManager.canAuthenticate` on API 30+, `KeyguardManager.isDeviceSecure` on API 24–29), event-to-boolean mapping (`Succeeded` → `true`, `FailedAttempt` → keep waiting, any `Error` → `false`), single-flight deduplication (concurrent callers share one prompt and await its result), waiter-counted cancellation, and zero result caching.
  - `BiometricPromptDriver` wraps `androidx.biometric:biometric:1.1.0` and opens settings via a fallback chain (`ACTION_BIOMETRIC_ENROLL` on API 30+ → `ACTION_SET_NEW_PASSWORD` → `ACTION_SECURITY_SETTINGS` → `ACTION_SETTINGS`) with `FLAG_ACTIVITY_NEW_TASK`.
  - `ForegroundActivityTracker` tracks the resumed `FragmentActivity` (`MainActivity` or `ShareActivity`) and clears it on `onActivityPaused` / `onActivityDestroyed` so no `Activity` leaks from the process-scoped `AppContainer`.
- **Android theme & dependencies:**
  - Added `androidx.biometric:biometric:1.1.0` (`implementation`) and pinned `androidx.fragment:fragment:1.9.2` (`api` in `:shared`).
  - Added `androidx.appcompat:appcompat:1.8.0` to `:androidApp` and migrated `Theme.Clink` parent to `Theme.AppCompat.Light.NoActionBar` / `Theme.AppCompat.NoActionBar` so `androidx.biometric`'s API 24–27 fallback `FingerprintDialogFragment` (`AlertDialog`) has an AppCompat theme. `Theme.Clink.Share` keeps its translucent window attributes.
  - Changed `MainActivity` and `ShareActivity` superclass from `ComponentActivity` to `FragmentActivity`.
- **iOS implementation (`iosMain`):** `IosIdentityVerifier` fails closed (`isSetUp()` → `false`, `confirm()` → `false`, `openSettings()` → no-op).
- **Tests:**
  - `AndroidIdentityVerifierTest` covering success + prompt details, all error codes, failed attempts followed by success/error, concurrent deduplication, single-caller vs. sole-caller cancellation, no caching across calls, missing activity / thrown exception, synchronous callback inside `showPrompt`, API 30+ and API 24–29 `isSetUp()` fresh reads, and `openSettings()` delegation.
  - `IosIdentityVerifierTest` covering the fail-closed stub behavior.

## Verification

### Ran and passed
- `bash ./gradlew :shared:testAndroidHostTest :androidApp:assembleDebug --console=plain` — `BUILD SUCCESSFUL`; 19 test XML files, 360 tests, 0 failures, 0 errors, 0 skipped.
- `bash ./gradlew :androidApp:dependencies --configuration debugRuntimeClasspath --console=plain | grep -E "androidx\.(biometric|fragment|appcompat)"` — confirmed resolved versions:
  - `androidx.fragment:fragment:1.9.2` (upgrades `biometric:1.1.0`'s transitive `1.2.5` and `appcompat:1.8.0`'s `1.5.4`)
  - `androidx.biometric:biometric:1.1.0`
  - `androidx.appcompat:appcompat:1.8.0` (upgrades `biometric:1.1.0`'s transitive `1.2.0`)
- Merged manifest inspection (`androidApp/build/intermediates/merged_manifests/debug/processDebugManifest/AndroidManifest.xml`) — confirmed `android.permission.USE_BIOMETRIC` and `android.permission.USE_FINGERPRINT` are merged.
- `javap -c -p` on `androidx.biometric.AuthenticatorUtils` inside `biometric-1.1.0.aar` — confirmed `isSupportedCombination(33023)` (`BIOMETRIC_WEAK | DEVICE_CREDENTIAL`) returns `true` on all API levels.

### Could not verify / Manual checks remaining
- **iOS build and tests (`:shared:compileTestKotlinIosSimulatorArm64` / `:shared:iosSimulatorArm64Test`):** Run on Linux host where `iosSimulatorArm64Test` is disabled (`simulator tests require macOS`). `:shared:compileTestKotlinIosSimulatorArm64` stopped during `:shared:compileKotlinIosSimulatorArm64` on pre-existing UIKit cinterop errors in `IosLinkActions.kt` (no errors in `IosIdentityVerifier.kt`, `MainViewController.kt`, or `AppContainer.kt`). Needs verification on macOS.
- **In this PR (manual on emulator):** Open Clink and share a link into Clink (`ShareActivity`) in both light and dark mode to verify `Theme.AppCompat` preserves `MainActivity` and `ShareActivity`'s translucent appearance.
- **Deferred to #39 (manual on emulator):** Real OS prompt and settings screens (fingerprint, screen-lock-only, no screen lock, and older Android API 24–27 fingerprint dialog / API 24–28 `KeyguardManager` device-credential fallback), because no screen invokes `IdentityVerifier` yet.
