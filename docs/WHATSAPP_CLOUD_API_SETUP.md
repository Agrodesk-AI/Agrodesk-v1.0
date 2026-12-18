# WhatsApp Cloud API Setup — Agrodesk

## Decision

BSP: **WhatsApp Cloud API (Meta direct)**. Zero platform fee, 1,000 free service msgs/mo, full webhook control, no middleman markup. Our inbox UI (D5/D20/D23/D25) replaces third-party team inboxes.

---

## Prerequisites

- [ ] Facebook personal account (admin)
- [ ] Meta Business account (business.facebook.com)
- [ ] Indian business documents for Meta Business Verification:
  - GST certificate / Udyam registration
  - PAN card
  - Business website or social media page
  - Business email on your own domain (helps verification)
- [ ] Dedicated phone number for WhatsApp Business (new SIM recommended — existing WhatsApp numbers must be deleted from the app first)
- [ ] SSL-enabled server for webhook endpoint (our API already has E6 webhook handling)

## Step-by-Step Setup

### Phase 1 — Accounts (Day 1)

1. **Create Meta Business account** at business.facebook.com if you don't have one
2. **Register as Meta developer** at developers.facebook.com/async/registration/
3. **Create a Meta App:**
   - Go to Meta App Dashboard → Create App
   - Use case: "Connect with customers through WhatsApp"
   - Select or create your business portfolio
4. **Click "Start using the API"** — this creates a WhatsApp Business Account (WABA) automatically
5. **Note your WABA ID** from the API Setup page

### Phase 2 — Business Verification (Day 1–7)

6. **Submit business verification** at Business Settings → Security Center → Start Verification
   - Upload GST certificate or Udyam registration
   - Business address, phone, website
   - Meta reviews in 2–7 business days (sometimes faster)
   - **Why:** Unverified = capped at 2 phone numbers, 250 templates, 250 messages/day

### Phase 3 — Phone Number (After verification or in parallel)

7. **Get a dedicated SIM** — new prepaid SIM is easiest. Don't use a number already on WhatsApp (you'd lose chat history)
8. **Add phone number** in App Dashboard → API Setup → Add Phone Number
9. **Verify via SMS or voice call** — Meta sends a code to the SIM
10. **Set two-step verification PIN** — save this securely
11. **Set display name** — rules: must reflect business name, no generic words alone, no URLs. Example: "Agrodesk" or "Agrodesk Tractors"

### Phase 4 — Permanent Token (Day 1)

12. **Create a System User** at Business Settings → Users → System Users → Add
    - Role: Admin
13. **Assign assets:**
    - Add your Meta App → Manage App
    - Add your WhatsApp Business Account → Full Control
14. **Generate token** with permissions:
    - `business_management`
    - `whatsapp_business_messaging`
    - `whatsapp_business_management`
15. **Store token** in env var `WHATSAPP_TOKEN` — this is permanent (unlike the test token)

### Phase 5 — Webhook (Day 1)

16. **Configure webhook URL** in App Dashboard → WhatsApp → Configuration:
    - Callback URL: `https://your-domain.com/v1/whatsapp/webhook`
    - Verify token: set in env var `WHATSAPP_VERIFY_TOKEN`
    - Subscribe to: `messages`, `message_status`
17. **Our E6 webhook handler** already validates the signature and processes inbound messages

### Phase 6 — Templates (Day 1–2)

18. **Create message templates** in WhatsApp Manager → Message Templates:

| Template | Category | Variables | Purpose |
|---|---|---|---|
| `owner_daily_brief_v1` | utility | 10 vars (en/hi/mr) | Nightly owner summary |
| `staff_handoff_ping_v1` | utility | 3 vars (name, customer, reason) | Alert staff on Mitra handoff |
| `job_card_summary_v1` | utility | 4 vars (name, job_no, model, bill) | Share job card on WhatsApp |
| `used_stock_share_v1` | marketing | 5 vars (name, dealer, item, price, url) | Share stock listing link |
| `service_due_reminder_v1` | utility | 4 vars (name, model, date, dealer) | Service due reminder |

19. **Template review** — typically under 24 hours. Only APPROVED templates can be sent outside 24h window.

### Phase 7 — Env Vars for Agrodesk

```env
# WhatsApp Cloud API
WHATSAPP_PHONE_NUMBER_ID=<from Meta App Dashboard>
WHATSAPP_TOKEN=<system user permanent token>
WHATSAPP_VERIFY_TOKEN=<your chosen string>
WHATSAPP_WABA_ID=<WhatsApp Business Account ID>
PLATFORM_WHATSAPP_NUMBER=+91XXXXXXXXXX
PUBLIC_WEB_URL=https://your-domain.com
```

## Code Changes Needed

Our `WhatsAppProvider` protocol (E6) has a `Fake` implementation. Need to:

1. **Create `CloudApiProvider`** implementing `WhatsAppProvider`:
   - `send_text(to, text)` → POST to `graph.facebook.com/v23.0/{PHONE_NUMBER_ID}/messages`
   - `send_template(to, template_name, language, components)` → same endpoint with template type
   - `send_image(to, image_url, caption)` → same endpoint with image type
2. **Wire webhook** — E6 already handles inbound; verify payload format matches Cloud API schema
3. **Switch provider** via env var `WHATSAPP_PROVIDER=cloud_api` (keep `fake` for dev/test)

## India Gotchas

- **Always use E.164 format** (`+91XXXXXXXXXX`). Omitting `+` causes Meta to prepend the sender's country code, potentially delivering to wrong number.
- **INR billing** — Meta requires Indian businesses to use INR billing by Dec 31, 2026. Set up payment method in Meta Business Suite.
- **Template language** — submit separate templates per language (en, hi, mr). Use `language.code` = `en`, `hi`, `mr` in the API call.
- **24h session window** — free-form messages (session messages) only work within 24h of customer's last message. Outside = must use template. Our outbox (E6) already handles this logic.
- **Number cap** — Unverified business: 2 numbers, 250 msgs/day. After verification: 20 numbers, starts at 1k/day, scales to 100k/day based on quality.

## Timeline

| Step | Duration |
|---|---|
| Account + app creation | 1 hour |
| Business verification | 2–7 business days |
| Phone number setup | 30 minutes |
| Token + webhook | 1 hour |
| Template submission + approval | 1–2 days |
| Code: CloudApiProvider | 2–4 hours |
| **Total to first real message** | **~1 week** (verification is the bottleneck) |

## Immediate Action Items

1. **You (manual):** Create Meta Business account + developer account + app
2. **You (manual):** Submit business verification with GST/Udyam docs
3. **You (manual):** Buy a dedicated SIM for the WhatsApp Business number
4. **Code (Claude):** Build `CloudApiProvider` implementing existing `WhatsAppProvider` protocol
5. **You (manual):** Register phone number + create templates after verification
6. **Code (Claude):** Set env vars, test end-to-end
