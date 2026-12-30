# Firebase Setup Guide (Spark Free Tier — ₹0)

## Mode 1: Local Demo (Recommended for Hackathon)
1. Run `.\setup.ps1` (installs Python packages, npm packages, and `firebase-tools`).
2. Run `.\start-demo.ps1` — starts Firebase Auth Emulator (`9099`), Firestore Emulator (`8080`), Emulator UI (`4000`), FastAPI (`8000`), and Vite (`5173`), and runs `backend/scripts/seed_demo.py`.

## Mode 2: Live Firebase Spark Project
1. Create a free Firebase project (Spark plan, no billing required) in Firebase Console.
2. Enable **Authentication → Email/Password** sign-in provider.
3. Enable **Cloud Firestore** in Standard Edition.
4. Deploy `firestore.rules` and `firestore.indexes.json` (`firebase deploy --only firestore`).
5. Generate a Service Account JSON key in **Project Settings → Service Accounts** and save it locally (never commit it).
6. Configure `backend/.env`:
   - `NEXROOT_MODE=live`
   - `NEXROOT_FIREBASE_PROJECT_ID=<your-project-id>`
   - `NEXROOT_FIREBASE_CREDENTIALS_PATH=<path-to-service-account.json>`
7. Configure `frontend/.env`:
   - `VITE_NEXROOT_MODE=live`
   - `VITE_FIREBASE_API_KEY=...`
   - `VITE_FIREBASE_AUTH_DOMAIN=...`
   - `VITE_FIREBASE_PROJECT_ID=...`
   - `VITE_FIREBASE_APP_ID=...`
8. Run `.\start-live.ps1`.
