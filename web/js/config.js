// Cloud accounts (optional).
//
// Leave both values empty and the app works exactly as before: profiles live on
// this device only. Fill them in (see docs/CLOUD-ACCOUNTS.md) and the app asks
// people to sign in with an email and password, and their movies follow them to
// every device.
//
// Both values are PUBLIC by design: they only identify your project. Your data
// is protected by the row-level security rules in supabase/schema.sql, which let
// each person read and write nothing but their own movies. Never put the
// "service_role" key here.
export const CLOUD = {
  url: "",      // for example "https://abcdefgh.supabase.co"
  anonKey: "",  // the "anon public" key from Supabase > Project Settings > API
};

// An OMDb key built into the app, so "Fill from OMDb" works the first time without any setup.
// People can still save their own key on the Profile screen, which then takes over.
// Anyone who can install the app can read this value, so use a free key you can replace
// at omdbapi.com. (Public repository: this stays empty here and is added when a release is built.)
export const OMDB_DEFAULT_KEY = "";
