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
