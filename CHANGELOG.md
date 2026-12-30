# Changelog

All notable changes to Agrodesk. Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Agents add a line under Unreleased in the same PR as the change.

## [Unreleased]

- Farmers can search rental equipment by title, type or tehsil. Desktop places active bookings beside the listings, and smaller screens have a shortcut to active bookings.

- DWEB-18 brings active requests onto the farmer buying page, adds room for multiline notes, and makes horsepower and buying-time choices easier to select.

- DWEB-18 puts search first in the farmer tractor catalogue and enlarges the used-stock and dealer-contact controls.

- DWEB-18 brings the farmer greeting and Talk and Chat actions into one compact banner. The dealer dashboard now shows separate lead KPI cards and groups attention links into pills on larger screens.

- REPO-15 restores fresh database setup, repairs existing databases affected by duplicate Alembic revision 0032, and adds a Windows local setup guide.

- REPO-05 restores local demo login for a farmer and a dealer owner with separate codes and an isolated development database.

- DWEB-15 adds illustrated shortcuts for farmers and five AI assistant portraits with workload counts and links for dealership owners.

- DWEB-15 brings Kisan Mitra and four shortcuts to the farmer home. Dealer owners can review used stock sales, dues collected, outstanding dues and urgent work before opening reports.

- AUTH-07 and ONB-01–03 add localized farmer and dealer sign-in, signup and guided setup. Dealer owners can register colleagues while awaiting approval.

- DWEB-14 configures React Bits and Kobra registries for the web app and adds project Codex connections for AffectUI, HorizonX and BeUI.

- DWEB-13 adds English, Hindi and Marathi public pages with farmer and dealer demos, language and theme controls and a Dashboard link.

### Added
- DWEB-11: Choose System, Light or Dark on sign-in, onboarding and farmer and dealer screens. Shared sheets keep their headings visible as content scrolls.
- DWEB-10: Added a [web design guide](DESIGN.md) with farmer and dealer dashboard concepts and a shared implementation checklist.
- LLM provider chosen (AGT-01): Anthropic Claude claude-haiku-5-5 for routine turns and claude-sonnet-5-5 for weak-retrieval turns, benchmarked live on the 113-case eval set (both 100% guardrail pass; 91% and 93% overall). Fixed the Anthropic nthropic-version header to 2023-06-01.
- AGT-07: Claude now authenticates with ANTHROPIC_API_KEY. An opt-in integration test checks the stored prompt version and token counts.

- Farmers get a Support screen (en/hi/mr) to raise complaints, service requests, parts enquiries and callbacks, see the acknowledgement and dealer replies, check their own service job status and parts availability; dealer staff get a Support inbox to take over, assign, reply and resolve cases.
- Customer support backend: farmers can raise complaints, service requests, parts enquiries and callbacks with deterministic en/hi/mr triage and an immediate acknowledgement; dealer staff get a tenant-scoped support inbox with take-over, assignment, idempotent replies and status transitions, and farmer lookups of own service jobs and parts availability never expose prices.
- Farmers can view and cancel their open rental needs from the rental page.
- Farmers can search shared tractor models, view horsepower and drivetrain, browse dealer used tractors, and open the existing dealer contact flow from the catalogue.
in
- CI now provisions Postgres and Redis and runs API lint, scoped type-checking, the full test suite with explicit cross-tenant coverage, the offline agent-eval harness smoke check, and web type-checking on every PR.
- The Riva golden eval set now has 113 conversations across English, Hindi, Marathi and code-mixed messages from six states, including 53 deterministic guardrail cases.
- Every Riva run can be traced to Langfuse with its prompt version, model, outcome, token usage and cost when Langfuse credentials are configured; traces contain no message text or phone numbers.
- The agent LLM layer now falls back to a configured secondary provider after the primary exhausts its retries on timeouts, network errors or 429/5xx, without retrying configuration errors on another vendor.
- Dada can share matching used stock with leads who consent to WhatsApp, with a cap of three automated messages per lead in seven days.
- Dealer owners can ask Munshi about overdue work, this week’s leads, staff workload, service jobs, and dues.
- Dealer controls have larger touch targets on mobile, with scrolling for long forms and tables.
- Dealer and farmer screens distinguish loading, empty results, and failures. Retry controls let users recover failed page requests.
- Stock and inbox photos upload directly to S3 in deployed environments. The API validates each photo and strips metadata before sharing it.
- The dealer workspace opens in dark mode and remembers a choice to use light mode.
- Kisan Mitra can prepare a tractor buying request from a chat. The farmer can review the model, timeline, and consent text before sharing it with a verified dealer.
- Farmers can chat with Kisan Mitra on the web, dictate a question in supported browsers, and view links to official subsidy information.
- Dealer dashboards warn when Riva, WhatsApp, or knowledge-base usage reaches a configured threshold. Hard limits block further usage.
- Riva respects each dealer’s monthly token budget and shows when the budget has been reached in the inbox.
- Farmer home redesign: quick-access tiles (Rent, Community, Buy) and Kisan Mitra chat bar.
- Rental host verification: admin can verify equipment listings, verified badge shown to renters.
- Rental terms are visible on the browse page and before farmers submit a listing or booking (en/hi/mr).
- Farmers can update rental rates and inclusions from My equipment. Renters see those details before sending a request.
- Real LLM moderation classifier for community posts (LLMClassifier using LLMProvider).
- Warned or suspended farmers can submit a private appeal, track its status, and read the platform moderator’s decision.
- Dealer agent renamed from Mitra to Riva across code, prompts, UI, i18n (en/hi/mr), and tests. Prompt version bumped to riva-v1.
- Tractor catalogue seed data: 96 models across 19 major Indian brands (Mahindra, Massey Ferguson, Sonalika, Swaraj, John Deere, New Holland, Escorts Kubota, Eicher, VST, Preet, Captain, Indo Farm, Force, ACE, Same Deutz-Fahr, Digitrac, Kartar, Standard, Kubota).
- WhatsApp notification hook on new rental needs (identifies nearby owners; delivery pending).
- Kisan Mitra chat placeholder page at /farm/chat.
- Subsidy KB: 5 central schemes + 4 Maharashtra state schemes with sources and dates. Template for adding states.
- Subsidy rules engine with "guidance, not approval" wording. API endpoint at GET /v1/farmer/subsidies.
- Team and agent workflow: AGENTS.md, docs/ROADMAP.md, docs/PROGRESS.md, docs/DECISIONS.md, docs/worklog/.

- Dealer workspace updates for inbox, stock, reporting, onboarding, and provider configuration.
- Agent handoff acknowledgements and attachment labels for the dealer inbox, plus a conversation evaluation suite.

### Changed
- The web app loads the Tailwind animation plugin with an ES module import, fixing the stylesheet build on Node 24.
- Switching community categories while more posts are loading keeps results in their original category.
- Roadmap audited against the code (REPO-06): stale “Built” lines and tasks corrected, REPO-03 and DWEB-09 ticked, and partial-progress notes added to partially built items.
- Voice direction documented: one Pipecat + Sarvam stack; the unmerged Plivo prototype is the starting point for VOICE-04, and the separate agrodesk.xyz agent is proposed for retirement.
- v1 scope is an all-India launch with web and Android for both farmers and dealers (see DECISIONS D-2026-12-17-01).
