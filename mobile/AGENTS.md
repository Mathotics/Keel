# Keel Android app

This directory is the Keel Android client: an Expo React Native app that talks to a Keel server over the JSON API. It is not the website, and it is not an Expo Router project.

Read [Android app shell](../docs/adr/android-app-shell.md) and [Android offline mode](../docs/adr/android-offline-mode.md) before changing sign-in, storage, or sync.

## Layout

- `index.js` registers `App`.
- `App.js` is the screen tree and React Native UI.
- `src/*.js` holds origin parsing, API calls, offline queue, and view models. Keep new logic here when it can be tested without a device.
- `src/*.test.js` sits beside the module it covers. Tests use `node:test` and `node:assert/strict`.
- `app.json` and `plugins/` hold native config. `plugins/withReleaseSigning.js` and `plugins/withFirebase.js` are the local config plugins.
- `assets/` holds icons.

There is no `src/app/` route folder, no TypeScript, and no Expo Router. Do not add those unless asked.

`App.js` imports from `./src/...`. The `src` modules use CommonJS (`require` / `module.exports`) so `npm test` can load them.

## Commands

This project uses npm (`package-lock.json`). From `mobile/`:

```powershell
npm test
npm run android
```

`npm run android` is `expo run:android`. Use it for the emulator debug loop. Leave Metro running. JavaScript reloads through Metro. Native modules and `app.json` need `npm run android` again.

Add an Expo or React Native package with `npx expo install <package>` so the version matches the SDK in `package.json`. Read the `expo` major version there, then fetch `https://docs.expo.dev/versions/v<major>.0.0/` before using an Expo API. Do not answer Expo API questions from memory.

Do not run `npx expo lint`, `npx tsc --noEmit`, EAS, or Expo Go as the done bar. This app has no TypeScript check, and the accepted phone install is a local release APK.

## Emulator and release

A `mobile/` screen change is finished only after the emulator loop in `.cursor/rules/android-emulator.mdc`. Follow `.cursor/skills/verify-keel/SKILL.md` for the rest of the done bar, including `npm test` and `poe scan-phone`.

Build a release APK with `scripts\build-android.ps1` (or `scripts\build-android.bat`) from the repository root. That script is for a real phone. Do not use it for the emulator loop. Do not use EAS. Do not invent a keystore. Signing files stay in `%LOCALAPPDATA%\Keel\` and stay out of git. The script sets version name and version code from the git tag.

## Native folders and secrets

`mobile/android` and `mobile/ios` are generated. Do not edit them by hand and do not commit them. Put lasting native settings in `app.json` or a config plugin.

Do not commit `mobile/node_modules`, `.env`, `mobile/google-services.json`, keystores, or `.local/keel.db`.

The emulator talks to this checkout at `http://10.0.2.2:8000` against `.local/keel.db`. Do not point it at the Pi or at `%LOCALAPPDATA%\Keel\keel.db`.

## Behavior

- The phone stores one server origin and a personal API token. Calls go to that origin's `/api/v1` and `/health`.
- Offline work uses the saved copy and the waiting queue. Follow the offline ADR.
- Mark controls with `accessibilityRole`, and set `accessibilityLabel` when visible text is not enough. See [Accessibility](../ACCESSIBILITY.md).
- A behavior change that already exists on the website or JSON API should stay consistent with those surfaces unless the ticket says otherwise.
