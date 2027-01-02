// SunFlip v5.2 — Stripe Webhook Supabase Edge Function (Deno)
// Verifies Stripe HMAC-SHA256 webhook signature and flips public.profiles.plan ('pro' | 'free').
// Deploy: supabase functions deploy stripe-webhook --no-verify-jwt
// Required secrets: STRIPE_WEBHOOK_SECRET, SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY

import { createClient } from 'https://esm.sh/@supabase/supabase-js@2.49.1';

const STRIPE_WEBHOOK_SECRET = Deno.env.get('STRIPE_WEBHOOK_SECRET') || '';
const SUPABASE_URL = Deno.env.get('SUPABASE_URL') || '';
const SUPABASE_SERVICE_ROLE_KEY = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') || '';

async function verifyStripeSignature(payload: string, sigHeader: string, secret: string): Promise<boolean> {
  if (!sigHeader || !secret) return false;
  const parts = Object.fromEntries(
    sigHeader.split(',').map((kv) => {
      const [k, v] = kv.split('=');
      return [k?.trim(), v?.trim()];
    })
  );
  const timestamp = parts['t'];
  const expectedSig = parts['v1'];
  if (!timestamp || !expectedSig) return false;

  // Reject replays older than 5 minutes
  const ageSec = Math.abs(Math.floor(Date.now() / 1000) - Number(timestamp));
  if (!Number.isFinite(ageSec) || ageSec > 300) return false;

  const key = await crypto.subtle.importKey(
    'raw',
    new TextEncoder().encode(secret),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign']
  );
  const signed = await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(`${timestamp}.${payload}`));
  const computed = Array.from(new Uint8Array(signed))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');

  if (computed.length !== expectedSig.length) return false;
  let diff = 0;
  for (let i = 0; i < computed.length; i++) {
    diff |= computed.charCodeAt(i) ^ expectedSig.charCodeAt(i);
  }
  return diff === 0;
}

Deno.serve(async (req) => {
  if (req.method !== 'POST') {
    return new Response('Method Not Allowed', { status: 405 });
  }

  const rawBody = await req.text();
  const sigHeader = req.headers.get('stripe-signature') || '';
  const valid = await verifyStripeSignature(rawBody, sigHeader, STRIPE_WEBHOOK_SECRET);
  if (!valid) {
    return new Response(JSON.stringify({ error: 'Invalid Stripe signature' }), { status: 400 });
  }

  const event = JSON.parse(rawBody);
  const supabase = createClient(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY);

  try {
    if (event.type === 'checkout.session.completed') {
      const session = event.data.object;
      const userId = session.client_reference_id || session.metadata?.user_id || null;
      const email = session.customer_details?.email || session.customer_email || null;
      const cleanEmail = email ? String(email).trim().toLowerCase() : null;
      const customerId = typeof session.customer === 'string' ? session.customer : null;
      const subId = typeof session.subscription === 'string' ? session.subscription : null;
      const nowIso = new Date().toISOString();

      if (userId) {
        await supabase
          .from('profiles')
          .update({
            plan: 'pro',
            stripe_customer_id: customerId,
            stripe_subscription_id: subId,
            updated_at: nowIso,
          })
          .eq('id', userId);
      } else if (cleanEmail) {
        const { data: existingProfile } = await supabase
          .from('profiles')
          .select('id')
          .ilike('email', cleanEmail)
          .maybeSingle();

        if (existingProfile?.id) {
          await supabase
            .from('profiles')
            .update({
              plan: 'pro',
              stripe_customer_id: customerId,
              stripe_subscription_id: subId,
              updated_at: nowIso,
            })
            .eq('id', existingProfile.id);
        } else {
          // Guest checkout: persist entitlement first, then send 1-tap Pro activation invite email
          await supabase.from('pending_pro_entitlements').upsert({
            email: cleanEmail,
            plan: 'pro',
            stripe_customer_id: customerId,
            stripe_subscription_id: subId,
            updated_at: nowIso,
          });
          try {
            const { data: invited } = await supabase.auth.admin.inviteUserByEmail(cleanEmail, {
              redirectTo: 'https://sunflip.app/?upgraded=1',
            });
            if (invited?.user?.id) {
              await supabase
                .from('profiles')
                .update({
                  plan: 'pro',
                  stripe_customer_id: customerId,
                  stripe_subscription_id: subId,
                  updated_at: nowIso,
                })
                .eq('id', invited.user.id);
            }
          } catch (inviteErr) {
            console.warn('[stripe-webhook] inviteUserByEmail skipped:', inviteErr);
          }
        }
      }
    } else if (
      event.type === 'customer.subscription.updated' ||
      event.type === 'customer.subscription.deleted'
    ) {
      const sub = event.data.object;
      const customerId = typeof sub.customer === 'string' ? sub.customer : null;
      const activeStatuses = new Set(['active', 'trialing']);
      const nextPlan =
        event.type === 'customer.subscription.deleted' || !activeStatuses.has(sub.status)
          ? 'free'
          : 'pro';
      const nowIso = new Date().toISOString();

      if (customerId) {
        await supabase
          .from('profiles')
          .update({
            plan: nextPlan,
            stripe_subscription_id: sub.id || null,
            updated_at: nowIso,
          })
          .eq('stripe_customer_id', customerId);
        await supabase
          .from('pending_pro_entitlements')
          .update({
            plan: nextPlan,
            stripe_subscription_id: sub.id || null,
            updated_at: nowIso,
          })
          .eq('stripe_customer_id', customerId);
      }
    }
  } catch (err) {
    console.error('[stripe-webhook] handler error:', err);
    return new Response(JSON.stringify({ error: 'Webhook processing failed' }), { status: 500 });
  }

  return new Response(JSON.stringify({ received: true }), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  });
});
