import { initializeApp, getApps } from 'firebase/app';
import {
  browserLocalPersistence,
  browserSessionPersistence,
  connectAuthEmulator,
  getAuth,
  setPersistence,
} from 'firebase/auth';

export const NEXROOT_MODE = (import.meta.env.VITE_NEXROOT_MODE || 'demo') as 'demo' | 'live';
export const IS_DEMO_MODE = NEXROOT_MODE === 'demo';

const projectId = import.meta.env.VITE_FIREBASE_PROJECT_ID || (IS_DEMO_MODE ? 'demo-nexroot' : '');

if (!IS_DEMO_MODE && (!projectId || projectId === 'demo-nexroot' || !import.meta.env.VITE_FIREBASE_API_KEY)) {
  throw new Error(
    'Live mode requires VITE_FIREBASE_API_KEY, VITE_FIREBASE_AUTH_DOMAIN, and a non-demo VITE_FIREBASE_PROJECT_ID.'
  );
}

const firebaseConfig = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY || 'demo-api-key',
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN || 'demo-nexroot.firebaseapp.com',
  projectId,
  storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET || undefined,
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID || undefined,
  appId: import.meta.env.VITE_FIREBASE_APP_ID || '1:000000000000:web:demonexroot',
  measurementId: import.meta.env.VITE_FIREBASE_MEASUREMENT_ID || undefined,
};

const app = getApps().length ? getApps()[0] : initializeApp(firebaseConfig);
export const firebaseAuth = getAuth(app);

let emulatorConnected = false;
if (IS_DEMO_MODE && !emulatorConnected) {
  const emulatorUrl = import.meta.env.VITE_FIREBASE_AUTH_EMULATOR_URL || 'http://127.0.0.1:9099';
  connectAuthEmulator(firebaseAuth, emulatorUrl, { disableWarnings: true });
  emulatorConnected = true;
}

export async function configureAuthPersistence(rememberMe: boolean): Promise<void> {
  await setPersistence(
    firebaseAuth,
    rememberMe ? browserLocalPersistence : browserSessionPersistence
  );
}
