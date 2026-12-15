# Graph Report - money-recovery-agent-6c1b55  (2026-12-15)

## Corpus Check
- 317 files · ~150,135 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 19 file(s) not represented in the graph (top: (none) 14, .example 2, .ini 1)

## Summary
- 2768 nodes · 9782 edges · 121 communities (78 shown, 43 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 256 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Service Jobs & Dues
- Business Hours & Moderation
- Lead Management
- Agent Runtime
- Rental Exchange
- Admin Layout
- Frontend Pages (Dues/Leads)
- DB Migrations (Init)
- Core Models & Base
- Farmer Community
- Dashboard & Briefs
- Agent Graph Builder
- Background Jobs
- User Management
- Platform Admin
- Detail Pages (Due/Lead/Job)
- Knowledge Base
- Inbox & Threads
- Frontend Pages (Dues/Quick Add)
- Dealers & Disputes
- Docker Compose
- Audit & Testing
- Media & Stock Matching
- Rental Detail Pages
- Parts Inventory
- Used Stock Router
- Settings Page
- Agent Guards
- Farmer Router
- WhatsApp Dispatch
- Stock Detail Pages
- Community Post Pages
- Login & Root Layout
- Stock & Service Errors
- Config & Media Core
- Customer Router
- Lead Import
- RLS Enforcement
- Account & Auth Profiles
- Trust & Badges
- Auth (OTP/Tokens)
- Storage Core
- Locations Router
- Tenant Context & Outbox
- Web Package Config
- DB Session & Deps
- Auth Dependencies
- Location Models
- Dealer Admin
- Customer Ref & Stock Schema
- Phone Normalization & Conftest
- Task Service
- Frontend Dependencies
- TypeScript Config
- Shared Query Helpers
- Dashboard Tests
- Import Tests
- Inbox Thread Pages
- Test Helpers (Leads)
- Trust Flags Router
- Public Listing Pages
- Tasks Router
- Web Component Aliases
- Planner Tests
- CI Workflows
- JWT Security
- Audit Router
- Job Card PDF
- OTP Test Helpers
- Settings Tests
- WhatsApp Webhook
- Community Migration
- Dues Migration
- Dealer Model & Catalogue
- PWA Manifest
- System Architecture Docs
- SMS Provider
- Package Scripts
- Stock Migration
- Tailwind Config
- Alembic Env
- Playwright Config
- Next.js Config
- Design Research Docs
- DB Roles Init
- MCP/Shadcn Config
- Frontend README
- React DOM
- Tailwind Merge
- Background Jobs Concept
- FastAPI Concept
- Repo Layout Concept
- Done Items Concept
- Next Items Concept
- Scale Plan Concept
- API Root Concept
- MVP Status
- Phase 1 Foundation
- Phase 2 Farmer
- Phase 3 Dealer

## God Nodes (most connected - your core abstractions)
1. `make_dealer_and_owner()` - 109 edges
2. `token_for()` - 96 edges
3. `Button` - 94 edges
4. `Card()` - 92 edges
5. `Base` - 80 edges
6. `set_tenant_context()` - 80 edges
7. `UUIDPKMixin` - 70 edges
8. `ServiceError` - 64 edges
9. `react` - 62 edges
10. `cn()` - 62 edges

## Surprising Connections (you probably didn't know these)
- `record_inbound_message()` --uses--> `InboundEvent`  [INFERRED]
  apps/api/app/services/message_service.py → packages/channels/whatsapp/base.py
- `record_status()` --uses--> `InboundEvent`  [INFERRED]
  apps/api/app/services/message_service.py → packages/channels/whatsapp/base.py
- `test_brief_job_sends_once_per_owner_per_day()` --uses--> `FakeWhatsAppProvider`  [INFERRED]
  apps/api/tests/test_dashboard.py → packages/channels/whatsapp/fake.py
- `test_brief_to_deactivated_owner_is_rejected()` --uses--> `FakeWhatsAppProvider`  [INFERRED]
  apps/api/tests/test_dashboard.py → packages/channels/whatsapp/fake.py
- `test_send_session_happy_path()` --uses--> `FakeWhatsAppProvider`  [INFERRED]
  apps/api/tests/test_outbox.py → packages/channels/whatsapp/fake.py

## Import Cycles
- 2-file cycle: `apps/api/app/services/dues_service.py -> apps/api/app/services/service_job_service.py -> apps/api/app/services/dues_service.py`
- 2-file cycle: `apps/api/app/services/job_card_service.py -> apps/api/app/services/service_job_service.py -> apps/api/app/services/job_card_service.py`
- 3-file cycle: `apps/api/app/services/__init__.py -> apps/api/app/services/task_service.py -> apps/api/app/services/service_job_service.py -> apps/api/app/services/__init__.py`
- 4-file cycle: `apps/api/app/services/__init__.py -> apps/api/app/services/task_service.py -> apps/api/app/services/dues_service.py -> apps/api/app/services/service_job_service.py -> apps/api/app/services/__init__.py`

## Hyperedges (group relationships)
- **Outbox Pattern Consumers** — docs_decisions_e6_whatsapp_gateway, docs_decisions_e8_mitra_agent, docs_decisions_d1_dashboard_brief, docs_decisions_d6_stock_leads_matching [EXTRACTED 1.00]
- **Tehsil Neighbour Map Dependents** — docs_system_design_v2_location_model, docs_system_design_v2_lead_routing, docs_system_design_v2_rental_exchange, docs_system_design_v2_community_feed [EXTRACTED 1.00]
- **Three-Phase MVP Build** — progress_phase1_foundation, progress_phase2_farmer, progress_phase3_dealer [EXTRACTED 1.00]
- **Protocol Adapter Pattern (Fake + Real)** — docs_decisions_e6_whatsapp_gateway, docs_decisions_e7_kb_rag, docs_decisions_e8_mitra_agent, docs_system_design_v2_voice [EXTRACTED 1.00]
- **Two-Layer Moderation (Code + LLM)** — docs_system_design_v2_moderation, docs_decisions_f3_community_feed [EXTRACTED 1.00]

## Communities (121 total, 43 thin omitted)

### Community 0 - "Service Jobs & Dues"
Cohesion: 0.05
Nodes (97): CustomerDue, ServiceJobLine, add_line(), create_due(), create_job(), delete_line(), _due_out(), _due_query() (+89 more)

### Community 1 - "Business Hours & Moderation"
Cohesion: 0.05
Nodes (93): add_business_hours(), _parse(), ContentClassifier, FakeClassifier, load_blocklist(), normalize_digits(), prescreen(), set_classifier() (+85 more)

### Community 2 - "Lead Management"
Cohesion: 0.06
Nodes (65): BuyingInterest, add_event(), create_lead(), _dealer_id(), _event_out(), get_lead(), list_events(), list_leads() (+57 more)

### Community 3 - "Agent Runtime"
Cohesion: 0.06
Nodes (64): _run(), run_for_message(), sweep_unprocessed(), _admin(), _fetch(), _inbound(), _setup(), test_agent_stays_silent_after_handoff() (+56 more)

### Community 4 - "Rental Exchange"
Cohesion: 0.09
Nodes (64): EquipmentListing, RentalBooking, RentalNeed, admin_bookings(), booking_events(), browse(), cancel_need(), contact() (+56 more)

### Community 5 - "Admin Layout"
Cohesion: 0.07
Nodes (53): AdminLayout(), items, allNavItems, AppLayout(), CountBadge(), INBOX_ROLES, LEADS_ROLES, NavItem (+45 more)

### Community 6 - "Frontend Pages (Dues/Leads)"
Cohesion: 0.07
Nodes (56): post(), DuesPage(), NewDueSheet(), submit(), LeadsPage(), STAGES, PartFormSheet(), save() (+48 more)

### Community 7 - "DB Migrations (Init)"
Cohesion: 0.05
Nodes (31): upgrade(), _apply_rls(), upgrade(), upgrade(), _apply_rls(), upgrade(), _apply_rls(), upgrade() (+23 more)

### Community 8 - "Core Models & Base"
Cohesion: 0.15
Nodes (28): AgentRun, Base, TimestampMixin, UUIDPKMixin, TractorCatalogue, ContentReport, ModerationItem, Post (+20 more)

### Community 9 - "Farmer Community"
Cohesion: 0.10
Nodes (42): Farmer, archive_post(), create_post(), decide(), _err(), feed(), get_post(), mark_helpful() (+34 more)

### Community 10 - "Dashboard & Briefs"
Cohesion: 0.09
Nodes (33): brief_preview(), dashboard(), _dealer(), get_brief_settings(), get_profile(), _profile_out(), put_brief_settings(), put_profile() (+25 more)

### Community 11 - "Agent Graph Builder"
Cohesion: 0.06
Nodes (18): AgentState, build_graph(), draft(), respond(), retrieve(), choose_model(), DraftOut, system_prompt() (+10 more)

### Community 12 - "Background Jobs"
Cohesion: 0.06
Nodes (17): run_agent(), sweep_unprocessed(), send_daily_briefs(), expire_reservations(), sweep_orphan_media(), process_pending(), check_stale_leads(), emit_overdue_alerts() (+9 more)

### Community 13 - "User Management"
Cohesion: 0.10
Nodes (28): User, me(), deactivate(), _dealer(), get_user(), invite(), list_staff(), _out() (+20 more)

### Community 14 - "Platform Admin"
Cohesion: 0.11
Nodes (33): make_dealer_and_owner(), make_platform_admin(), token_for(), _admin_h(), test_admin_dealer_list(), test_admin_dispute_list(), _seed_catalogue(), test_catalogue_lists_shared_rows() (+25 more)

### Community 15 - "Detail Pages (Due/Lead/Job)"
Cohesion: 0.09
Nodes (40): DueDetailPage(), MODES, LeadDetail(), JobCardPage(), DeliverSheet(), submit(), JobDetail(), move() (+32 more)

### Community 16 - "Knowledge Base"
Cohesion: 0.08
Nodes (23): create_from_json(), delete_document(), _doc_out(), list_documents(), search(), upload_pdf(), DocumentCreateIn, DocumentOut (+15 more)

### Community 17 - "Inbox & Threads"
Cohesion: 0.12
Nodes (34): get_thread(), list_threads(), _raise(), reply(), resume_agent(), summary(), take_over(), InboxSummaryOut (+26 more)

### Community 18 - "Frontend Pages (Dues/Quick Add)"
Cohesion: 0.05
Nodes (44): Filter, KINDS, Stat(), QuickAdd(), SOURCES, BuyPage(), loadConsent(), submit() (+36 more)

### Community 19 - "Dealers & Disputes"
Cohesion: 0.12
Nodes (33): Dealer, DealersPage(), Filter, Dispute, DisputesPage(), Item, ModerationPage(), BADGES (+25 more)

### Community 20 - "Docker Compose"
Cohesion: 0.05
Nodes (47): command, depends_on, environment, image, volumes, working_dir, environment, healthcheck (+39 more)

### Community 21 - "Audit & Testing"
Cohesion: 0.15
Nodes (32): _audit(), _h(), test_audit_log_is_append_only_for_app_role(), test_audit_records_sensitive_changes(), test_deactivate_and_role_change_revoke_tokens_now(), test_sign_out_everywhere_and_refresh(), _line(), test_delivery_bills_from_lines_and_creates_due() (+24 more)

### Community 22 - "Media & Stock Matching"
Cohesion: 0.14
Nodes (28): _sig(), signed_url(), verify(), LeadEvent, LeadStockLink, auto_tasks_for_lead(), auto_tasks_for_stock(), _covers() (+20 more)

### Community 23 - "Rental Detail Pages"
Cohesion: 0.11
Nodes (30): BookingPage(), load(), run(), STATE_ACTIONS, ListingForm(), MyEquipmentPage(), load(), setStatus() (+22 more)

### Community 24 - "Parts Inventory"
Cohesion: 0.15
Nodes (21): PartsInventory, create_part(), get_part(), list_parts(), _out(), _raise(), restock_part(), update_part() (+13 more)

### Community 25 - "Used Stock Router"
Cohesion: 0.23
Nodes (27): create_stock(), delete_photo(), _get(), get_media(), get_stock(), _ids(), _lead(), list_stock() (+19 more)

### Community 26 - "Settings Page"
Cohesion: 0.08
Nodes (26): SettingsPage(), Tab, TABS, ActivitySection(), AuditRow, Category, CATS, MONEY (+18 more)

### Community 27 - "Agent Guards"
Cohesion: 0.11
Nodes (19): guard_input(), guard_output(), escalation_reason(), injection_reason(), output_violation(), detect_script(), unique_lang_for_script(), _code_aliases() (+11 more)

### Community 28 - "Farmer Router"
Cohesion: 0.14
Nodes (15): get_me(), _me(), onboard(), patch_me(), _raise(), _check_lang(), FarmerOnboardIn, FarmerOut (+7 more)

### Community 29 - "WhatsApp Dispatch"
Cohesion: 0.13
Nodes (9): _dispatch_one(), _dispatch_to_user(), InboundEvent, OptOutError, ProviderError, ProviderResult, WhatsAppProvider, get_provider() (+1 more)

### Community 30 - "Stock Detail Pages"
Cohesion: 0.12
Nodes (24): Row(), SheetKind, CONDITIONS, specLine(), StockCard(), View, LeadStockFits(), LinkState() (+16 more)

### Community 31 - "Community Post Pages"
Cohesion: 0.15
Nodes (21): PostPage(), load(), send(), NewPostPage(), submit(), UNITS, CommunityPage(), PostCard() (+13 more)

### Community 32 - "Login & Root Layout"
Cohesion: 0.13
Nodes (21): sendOtp(), metadata, RootLayout(), viewport, OfflineIndicator(), api(), refresh(), detectBrowserLocale() (+13 more)

### Community 33 - "Stock & Service Errors"
Cohesion: 0.22
Nodes (17): UsedStock, ServiceError, today_ist(), add_photo(), _check(), _clean_reg(), create(), days_in_stock() (+9 more)

### Community 34 - "Config & Media Core"
Cohesion: 0.11
Nodes (6): get_settings(), Settings, clean_image(), CleanImage, LocalStorage, MediaError

### Community 35 - "Customer Router"
Cohesion: 0.22
Nodes (12): create_or_get(), get_customer(), opt_out(), _out(), update_customer(), CustomerCreateIn, CustomerOut, CustomerUpdateIn (+4 more)

### Community 36 - "Lead Import"
Cohesion: 0.16
Nodes (11): import_leads(), ImportMapping, ImportResult, ImportRowError, _cell(), _col_index(), _default_next_action(), ImportError_ (+3 more)

### Community 37 - "RLS Enforcement"
Cohesion: 0.11
Nodes (9): assert_rls_enforced(), RlsBypassRoleError, lifespan(), _FakeConn, _FakeEngine, _FakeResult, test_guard_local_opt_out(), test_guard_refuses_bypass_roles() (+1 more)

### Community 38 - "Account & Auth Profiles"
Cohesion: 0.16
Nodes (12): Account, account_for_principal(), profiles(), generate_code(), hash_code(), verify_code(), get_or_create_account(), list_profiles() (+4 more)

### Community 39 - "Trust & Badges"
Cohesion: 0.19
Nodes (12): FarmerBadge, TrustFlag, my_trust(), admin_revoke(), badges_for(), detect_rating_rings(), progress(), qualifies() (+4 more)

### Community 40 - "Auth (OTP/Tokens)"
Cohesion: 0.26
Nodes (16): issue_tokens(), otp_request(), otp_verify(), refresh(), sign_out_all(), switch_profile(), tokens_for_account(), OtpRequestIn (+8 more)

### Community 41 - "Storage Core"
Cohesion: 0.14
Nodes (8): get_storage(), Storage, Attention, attention(), expire_reservations(), sweep_orphan_media(), test_attention_text_trims_and_all_clear(), test_storage_rejects_traversal()

### Community 42 - "Locations Router"
Cohesion: 0.23
Nodes (13): districts(), nearby(), _out(), set_neighbours(), states(), tehsils(), villages(), NearbyTehsilOut (+5 more)

### Community 43 - "Tenant Context & Outbox"
Cohesion: 0.30
Nodes (14): clear_tenant_context(), set_tenant_context(), enqueue(), process_pending(), _make_session_conversation(), _mklead_and_customer(), test_dead_letter_after_max_attempts(), test_opted_out_customer_rejects() (+6 more)

### Community 44 - "Web Package Config"
Cohesion: 0.13
Nodes (20): devDependencies, autoprefixer@^10.4.20, eslint@^9.0.0, eslint-config-next@^15.0.0, postcss@^8.5.0, @types/node@^22.0.0, @types/react@^19.0.0, @types/react-dom@^19.0.0 (+12 more)

### Community 45 - "DB Session & Deps"
Cohesion: 0.16
Nodes (4): session_scope(), get_session_platform(), get_session_tenant(), health()

### Community 46 - "Auth Dependencies"
Cohesion: 0.16
Nodes (8): _check_staff_live(), get_current_farmer(), get_current_user(), require_role(), list_catalogue(), set_overlay(), CatalogueRowOut, DealerOverlayIn

### Community 47 - "Location Models"
Cohesion: 0.19
Nodes (14): DealerServiceArea, District, _Named, State, Tehsil, TehsilNeighbour, Village, get_tehsil_chain() (+6 more)

### Community 48 - "Dealer Admin"
Cohesion: 0.18
Nodes (7): AdminDealerOut, create_dealer(), list_dealers(), DealerCreateIn, DealerOut, DealerWithOwner, create_dealer_with_owner()

### Community 49 - "Customer Ref & Stock Schema"
Cohesion: 0.18
Nodes (15): CustomerRef, InterestIn, LeadStockMatchOut, LinkOut, PhotoOut, PublicListingOut, ReserveIn, SellIn (+7 more)

### Community 50 - "Phone Normalization & Conftest"
Cohesion: 0.12
Nodes (5): normalize_phone(), client(), truncate_db(), main(), main()

### Community 51 - "Task Service"
Cohesion: 0.23
Nodes (11): BadOutcome, get(), list_today(), mark_outcome(), outcomes_for(), suggest_for(), suggest_next_action(), TaskClosed (+3 more)

### Community 52 - "Frontend Dependencies"
Cohesion: 0.11
Nodes (19): dependencies, clsx@^2.1.1, date-fns@^4.1.0, date-fns-tz@^3.2.0, idb@^8.0.0, lucide-react@^0.454.0, next@^15.0.0, next-intl@^3.26.0 (+11 more)

### Community 53 - "TypeScript Config"
Cohesion: 0.11
Nodes (18): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+10 more)

### Community 55 - "Dashboard Tests"
Cohesion: 0.30
Nodes (14): _hdr(), _invite(), _ist(), _lead(), _make_overdue(), test_brief_job_respects_settings_and_window(), test_brief_job_sends_once_per_owner_per_day(), test_brief_preview_text() (+6 more)

### Community 56 - "Import Tests"
Cohesion: 0.39
Nodes (15): _csv(), _post(), test_acceptance_100_rows_10_dup_5_invalid(), test_bad_phone_is_reported(), test_bad_source_is_reported(), test_cross_tenant_import(), test_csv_all_valid_creates_leads(), test_dry_run_writes_nothing() (+7 more)

### Community 57 - "Inbox Thread Pages"
Cohesion: 0.20
Nodes (16): Bubble(), InboxThreadPage(), send(), setOwner(), RunNote(), PairActions(), mark(), share() (+8 more)

### Community 58 - "Test Helpers (Leads)"
Cohesion: 0.31
Nodes (13): future(), _mklead(), test_dealer_a_cannot_touch_dealer_b_lead(), test_list_leads_is_tenant_scoped(), _create_lead(), test_create_lead_rejects_bad_source(), test_create_lead_requires_next_action(), test_events_count_matches_transitions() (+5 more)

### Community 59 - "Trust Flags Router"
Cohesion: 0.23
Nodes (8): close_flag(), CloseIn, FlagOut, flags(), MyTrustOut, recompute_now(), revoke(), RevokeIn

### Community 60 - "Public Listing Pages"
Cohesion: 0.18
Nodes (9): Lang, Listing(), MESSAGES, PublicListingPage(), WithLang(), Page(), Props, apiUrl() (+1 more)

### Community 61 - "Tasks Router"
Cohesion: 0.33
Nodes (7): _out(), outcome(), suggest(), today(), SuggestOut, TaskOut, TaskOutcomeIn

### Community 62 - "Web Component Aliases"
Cohesion: 0.14
Nodes (13): aliases, components, ui, utils, rsc, $schema, style, tailwind (+5 more)

### Community 64 - "Planner Tests"
Cohesion: 0.37
Nodes (10): _mklead(), _remove_pending_tasks(), _set_next_action_at(), test_generate_tasks_idempotent(), test_generate_tasks_skips_leads_without_owner(), test_outcome_bought_elsewhere_doesnt_reschedule(), test_outcome_reschedules_lead(), test_overdue_alerts_once_per_day() (+2 more)

### Community 65 - "CI Workflows"
Cohesion: 0.15
Nodes (12): runs-on, steps, jobs, api, name, on, pull_request, push (+4 more)

### Community 66 - "JWT Security"
Cohesion: 0.21
Nodes (5): get_principal(), create_access_token(), create_refresh_token(), decode_token(), _now()

### Community 67 - "Audit Router"
Cohesion: 0.21
Nodes (3): AuditLog, AuditOut, list_audit()

### Community 68 - "Job Card PDF"
Cohesion: 0.24
Nodes (4): _CardPDF, generate(), _inr(), fmt_inr()

### Community 69 - "OTP Test Helpers"
Cohesion: 0.33
Nodes (6): last_otp_for(), _peek_code_hash_and_set(), test_happy_path(), test_rate_limit(), test_unknown_phone_gets_onboarding_token(), test_wrong_and_replay_otp()

### Community 70 - "Settings Tests"
Cohesion: 0.45
Nodes (8): _hdr(), _invite(), test_deactivate_reassigns_open_work(), test_dealer_profile(), test_invite_duplicate_phone_is_409(), test_list_staff_with_workload_and_tenancy(), test_owner_guards(), _world()

### Community 71 - "WhatsApp Webhook"
Cohesion: 0.47
Nodes (8): _post_webhook(), _set_dealer_whatsapp(), test_bad_signature_rejected(), test_inbound_message_creates_conversation(), test_opt_out_marks_customer(), test_status_updates_message(), test_unknown_dealer_does_not_crash(), test_webhook_replay_is_idempotent()

### Community 72 - "Community Migration"
Cohesion: 0.36
Nodes (6): _farmer(), _in(), _pk(), _rls(), _ts(), upgrade()

### Community 73 - "Dues Migration"
Cohesion: 0.36
Nodes (6): _fk(), _in(), _rls(), _timestamps(), upgrade(), _uuid_pk()

### Community 74 - "Dealer Model & Catalogue"
Cohesion: 0.31
Nodes (3): DealerModel, list_for_dealer(), upsert_dealer_overlay()

### Community 75 - "PWA Manifest"
Cohesion: 0.22
Nodes (8): background_color, description, display, icons, name, short_name, start_url, theme_color

### Community 78 - "Package Scripts"
Cohesion: 0.25
Nodes (8): scripts, build, dev, e2e, e2e:install, lint, start, typecheck

### Community 79 - "Stock Migration"
Cohesion: 0.43
Nodes (4): _fk(), _in(), _rls(), upgrade()

### Community 80 - "Tailwind Config"
Cohesion: 0.33
Nodes (5): tailwindcss@^3.4.14, tailwindcss-animate@^1.0.7, config, tailwindcss, tailwindcss-animate

### Community 85 - "Design Research Docs"
Cohesion: 0.67
Nodes (3): Baseline Measurement Sheet, Interview Guides (Dealers + Farmers), v1 Assumptions (7)

## Knowledge Gaps
- **17 isolated node(s):** `npx`, `agrodesk-api`, `Agrodesk Monorepo Layout`, `FastAPI API Server`, `Next.js 15 PWA Frontend` (+12 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 641 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **43 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `set_tenant_context()` connect `Tenant Context & Outbox` to `Service Jobs & Dues`, `Business Hours & Moderation`, `Lead Management`, `Agent Runtime`, `Settings Tests`, `Trust & Badges`, `Storage Core`, `Dashboard & Briefs`, `Agent Graph Builder`, `Background Jobs`, `DB Session & Deps`, `Auth Dependencies`, `Platform Admin`, `Phone Normalization & Conftest`, `Audit & Testing`, `Media & Stock Matching`, `Dashboard Tests`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **What connects `npx`, `agrodesk-api`, `Agrodesk Monorepo Layout` to the rest of the system?**
  _17 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Service Jobs & Dues` be split into smaller, more focused modules?**
  _Cohesion score 0.050544401158725404 - nodes in this community are weakly interconnected._
- **Why does `build_graph()` connect `Agent Graph Builder` to `Agent Runtime`, `Agent Guards`, `Shared Query Helpers`?**
  _High betweenness centrality (0.021) - this node is a cross-community bridge._
- **Should `Business Hours & Moderation` be split into smaller, more focused modules?**
  _Cohesion score 0.05075096899224806 - nodes in this community are weakly interconnected._
- **Why does `make_dealer_and_owner()` connect `Platform Admin` to `Planner Tests`, `Business Hours & Moderation`, `Agent Runtime`, `OTP Test Helpers`, `Settings Tests`, `WhatsApp Webhook`, `Tenant Context & Outbox`, `Dealer Admin`, `Audit & Testing`, `Dashboard Tests`, `Import Tests`, `Test Helpers (Leads)`?**
  _High betweenness centrality (0.017) - this node is a cross-community bridge._
- **Should `Lead Management` be split into smaller, more focused modules?**
  _Cohesion score 0.05694011768778124 - nodes in this community are weakly interconnected._