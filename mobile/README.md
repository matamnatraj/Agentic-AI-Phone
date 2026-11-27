# Agentic Assistant — Mobile app (Flutter, Android + iOS)

The user-facing app from the DPR: voice and chat with the assistant, approval cards for anything that changes data, tasks and reminders, memory controls, connected services, subscriptions, and privacy controls. Runs in English, Hindi, Telugu, Spanish, French and Arabic (Arabic is laid out right-to-left).

## Run it against the local backend

```bash
# 1. Backend (from ../backend), dev mode with simulated Google and a fake model
uvicorn app.main:factory --factory --host 0.0.0.0

# 2. App, on an Android emulator (the emulator reaches your machine at 10.0.2.2)
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000 --dart-define=AUTH_MODE=dev
```

On the iOS simulator use `API_BASE_URL=http://localhost:8000`. In dev mode you sign in with any name. To unlock paid features, open Profile → Upgrade, which buys a plan with a dev token. Then try "Prepare my day for tomorrow".

## Build settings (`--dart-define`)

| Name | Values | Meaning |
|---|---|---|
| `API_BASE_URL` | URL | Backend base URL (HTTPS in production; plain HTTP is allowed only for 10.0.2.2/localhost) |
| `AUTH_MODE` | `dev` (default) / `firebase` | `firebase` enables Google, Apple (iOS) and email sign-in, store billing and push notifications |
| `GOOGLE_SERVER_CLIENT_ID` | OAuth web client id | Needed by Google Sign-In on Android (from the Firebase project) |

## Screens (DPR Part F)

| Screen | File |
|---|---|
| Sign-in (dev / Google / Apple / email) | `lib/screens/sign_in_screen.dart` |
| Home: greeting, voice orb, input, suggestions, pending approvals, recent conversations | `home_screen.dart` |
| Voice: listens only while open and only after you tap | `voice_screen.dart` |
| Chat with inline agent runs and approval cards; copy, read aloud, share to WhatsApp | `chat_screen.dart`, `widgets/run_panel.dart`, `widgets/approval_card.dart` |
| Agent run details: plan, steps, verification, cancel, result | `run_screen.dart` |
| Agents: capabilities on your plan, connected services (Google OAuth) | `agents_screen.dart`, `integrations_screen.dart` |
| Activities: tasks, reminders, history | `activities_screen.dart` |
| Profile: plan and usage, language, memory, export, clear history, delete account | `profile_screen.dart`, `memory_screen.dart` |
| Upgrade: plans, purchase, restore | `paywall_screen.dart` |

Approval cards show the backend's own description of the action, such as the real recipient of an email. The app never decides on its own what needs approval.

## Tests

```bash
flutter analyze
flutter test        # 21 tests: contract, user journeys, languages, RTL, large text
```

- `test/contract_test.dart` parses **real backend responses**, recorded by `backend/scripts/record_mobile_fixtures.py` into `test/fixtures/`. Re-record them whenever the API changes.
- `test/app_test.dart` drives the app against a fake backend built from those recordings. It covers sign-in, "prepare my day" with approve-all, declining, quota errors with upgrade, Arabic right-to-left, every launch language on every tab, 200% text size, memory, paywall purchase, agents, activities and voice.

## Before release: things only you can set up

| Item | Where |
|---|---|
| Firebase project: add Android + iOS apps; put `google-services.json` in `android/app/` and `GoogleService-Info.plist` in `ios/Runner/`; enable Google, Apple and Email sign-in | Firebase console |
| Android: add the Google Services Gradle plugin, and the SHA-1/SHA-256 of your signing keys in Firebase (needed for Google Sign-In) | `android/` + Firebase |
| iOS: Sign in with Apple capability; Push Notifications + Background Modes (remote notifications); upload the APNs key to Firebase; add the `REVERSED_CLIENT_ID` URL scheme for Google Sign-In; raise the deployment target if Firebase requires it | Xcode |
| Store products `starter_monthly`, `pro_monthly`, `premium_monthly` (+ annual) | Play Console, App Store Connect |
| App id / bundle id: currently `com.agenticassistant.assistant`; change it once the brand is chosen | `android/app/build.gradle.kts`, Xcode |
| Release signing (upload key, provisioning profiles), app icon and name | Play Console, Xcode |
| Native-speaker review of `lib/l10n/app_{hi,te,es,fr,ar}.arb`. These are draft translations | translators |
| Real-device testing of voice in each language (speech quality depends on the device's engine) | devices |

## Not built yet

- Native integrations from DPR §10: Android assistant entry point, iOS App Intents / Siri Shortcuts, share extensions.
- Handling for push-notification taps (opening the approval when one is tapped).
- Offline caching.
