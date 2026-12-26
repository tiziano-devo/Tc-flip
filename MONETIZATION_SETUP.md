# SunFlip Monetization & Multi-User Launch Playbook

Everything in the codebase is wired and ready for **Supabase Auth + Cloud Sync + Stripe Pro Subscriptions + True Free/Pro Feed Gating**. Out of the box (while `sunflip-config.js` is blank), SunFlip runs in **Local-First Owner Mode** with zero errors and all Pro features unlocked.

Follow these 5 steps (~10 minutes, $0/mo fixed cost on Supabase Free + GitHub Actions Free + Stripe pay-as-you-go) to open SunFlip to paying users:

---

## Step 1: Create Your Free Supabase Project (Auth + Cloud Sync + Gated Pro Feed)
1. Go to [supabase.com](https://supabase.com) → **New Project** (name: `sunflip`).
2. Open **SQL Editor** → paste the entire contents of [`supabase/schema.sql`](./supabase/schema.sql) → click **Run**.
   - Creates `profiles`, `user_state`, Pro-gated `feeds`, and `waitlist_requests` with Row-Level Security (RLS).
3. In **Authentication → URL Configuration**, add your live URL (e.g., `https://sunflip.app` and/or `https://tiziano-devo.github.io/Tc-flip/`) to **Site URL** and **Redirect URLs**.
4. *(Optional)* Enable **Google** under **Authentication → Providers** for 1-tap Android/Chrome sign-in (Email Magic Link works automatically out of the box).
5. Copy your **Project URL**, **anon public key**, and **service_role secret key** from **Project Settings → API**.

---

## Step 2: Create Your Stripe Pro Products & Payment Links
1. In [dashboard.stripe.com](https://dashboard.stripe.com) → **Products** → create:
   - **SunFlip Pro Monthly** — `$15.00 / month` (or `$9.00 / month` Founding Beta)
   - **SunFlip Pro Annual** — `$119.00 / year`
2. For each product, click **Create Payment Link** → set After-payment redirect to your SunFlip URL.
3. Enable the **Customer Portal** under **Settings → Billing → Customer Portal** so Pro users can cancel or update cards in 1 tap.

---

## Step 3: Deploy the 2 Supabase Edge Functions (Stripe Webhook + Billing Portal)
Install the Supabase CLI (`npm i -g supabase`), link your project, and run:

```bash
supabase login
supabase link --project-ref YOUR_PROJECT_REF

supabase secrets set \
  STRIPE_SECRET_KEY="sk_live_..." \
  STRIPE_WEBHOOK_SECRET="whsec_..."

supabase functions deploy stripe-webhook --no-verify-jwt
supabase functions deploy create-portal-session
```

Then in **Stripe → Developers → Webhooks → Add endpoint**:
- **URL:** `https://YOUR_PROJECT_REF.supabase.co/functions/v1/stripe-webhook`
- **Events to listen to:**
  - `checkout.session.completed`
  - `customer.subscription.updated`
  - `customer.subscription.deleted`
- Copy the Signing Secret (`whsec_...`) into `supabase secrets set STRIPE_WEBHOOK_SECRET=...`.

---

## Step 4: Connect GitHub Actions to Push the Live Pro Feed
In your GitHub repo (**Settings → Secrets and variables → Actions → New repository secret**), add:
- `SUPABASE_URL` = `https://YOUR_PROJECT_REF.supabase.co`
- `SUPABASE_SERVICE_ROLE_KEY` = your Supabase `service_role` key

On every 4-hour sweep, `scraper.py` automatically:
1. Writes the public 1-gem preview feed to `deals_free.json` (served to Free users).
2. Pushes the full live catalog gems feed directly into Supabase `public.feeds` (`id = 'twincities_pro'`), which Postgres RLS blocks for non-Pro users!

---

## Step 5: Paste Your 4 Public Keys into `sunflip-config.js` & Launch!
Edit [`sunflip-config.js`](./sunflip-config.js) with your **public** keys (safe to commit):
```js
window.SUNFLIP_CONFIG = {
  supabaseUrl: 'https://YOUR_PROJECT_REF.supabase.co',
  supabaseAnonKey: 'eyJhbGciOi...',
  stripeCheckoutUrl: 'https://buy.stripe.com/...',
  stripeAnnualUrl: 'https://buy.stripe.com/...',
  ownerModeWhenUnconfigured: true
};
```
Commit & push — SunFlip immediately switches into live multi-user SaaS mode with Magic Link / Google sign-in, cross-device cloud sync, Stripe Pro checkout, 1-tap Customer Portal billing, and real server-enforced Pro feed gating!

*(Optional custom domain)*: Register `sunflip.app` on Cloudflare Registrar or Porkbun (~$14/yr), add a `CNAME` file containing `sunflip.app` to this repo, and point DNS to GitHub Pages.
