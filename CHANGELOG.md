# Changelog

All notable changes to Agrodesk. Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Agents add a line under Unreleased in the same PR as the change.

## [Unreleased]

### Added
- Farmers can view and cancel their open rental needs from the rental page.
- Farmers can search shared tractor models, view horsepower and drivetrain, browse dealer used tractors, and open the existing dealer contact flow from the catalogue.
- CI now provisions Postgres and Redis and runs API lint, scoped type-checking, the full test suite with explicit cross-tenant coverage, the offline agent-eval harness smoke check, and web type-checking on every PR.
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
