// SunFlip Public Client Configuration
// Safe to commit: only public URLs & Supabase anon key belong here (NEVER put Stripe secret or Supabase service_role keys in this file).
// Follow MONETIZATION_SETUP.md to fill these 4 values when you're ready to open SunFlip to public users & paid Pro subscriptions.
window.SUNFLIP_CONFIG = {
  // 1. Supabase Project URL (e.g., 'https://abcdefghijkl.supabase.co')
  supabaseUrl: 'https://zuyqqclhqeolovgddyse.supabase.co',
  // 2. Supabase Public Anon/Publishable Key (safe for browser; protected by Postgres RLS in supabase/schema.sql)
  supabaseAnonKey: 'sb_publishable_5NgsmTFal_pJFqRGEprQcQ_XFsMao2V',
  // 3. Stripe Payment Link for Monthly Pro ($15/mo or $9/mo Founding Beta)
  stripeCheckoutUrl: 'https://buy.stripe.com/bJe8wP2fSaIa8kS9Eb2sM02',
  // 4. Optional Stripe Payment Link for Annual Pro ($119/yr)
  stripeAnnualUrl: 'https://buy.stripe.com/7sY28rbQs3fIat03fN2sM01',
  // Keeps all Pro features unlocked in local-first Owner Mode while supabaseUrl is empty
  ownerModeWhenUnconfigured: true
};
