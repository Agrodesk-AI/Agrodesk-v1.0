# Design documents

Start with the [shared Agrodesk web design guide](../../DESIGN.md). It includes the [dealer dashboard](dealer-dashboard.png) and [farmer dashboard](farmer-dashboard.png) concepts.

Living documents for v1. They are Claude Docs today; export each to Markdown into this folder (same name) when it is approved, so every teammate and agent can read it from the repo.

| Document | Link | Export to |
|---|---|---|
| v1 deployment roadmap | https://claude.ai/artifact/E1F5VbB3nKXiKsTGfYe6BH | `docs/design/v1-roadmap.md` |
| Web high-level design (HLD) | https://claude.ai/artifact/QRZ3tWgWWS7TLMpmwwYtyn | `docs/design/web-hld.md` |
| Web low-level design (LLD) | https://claude.ai/artifact/VVfbnWfCVv1toQ5M2fWDVh | `docs/design/web-lld.md` |
| Web security and production checklist | https://claude.ai/artifact/L5R49tHVCzmGxvKqmuHz9o | `docs/design/security-web.md` |
| Android security and production checklist | https://claude.ai/artifact/U2PA7XjYhBrJgMa16P3wZK | `docs/design/security-android.md` |
| Mobile app design | https://claude.ai/artifact/9GCvkarLJq6gbchNQND3aZ | `docs/design/mobile-app.md` |
| UI design system | https://claude.ai/artifact/RbrgsMxEieHBdL3MBgq5Np | `docs/design/design-system.md` |

## App flow (startup to workspace)

1. App or website opens.
2. Not signed in → Clerk sign-in or sign-up (Google, email or phone OTP).
3. Signed in but no role → "Are you a Farmer or a Dealer?" (saved by the API). Invited staff skip this.
4. Farmer → farmer onboarding (language, location state → village, farm size, crops, WhatsApp, consent) → farmer workspace (Kisan Mitra, subsidy guidance, rentals, community, used stock).
5. Dealer → dealer onboarding (create dealership or join by invite; verified in ops console before agents run) → dealer workspace (leads, Today, inbox, Riva, Munshi, Dada, service, dues, stock, dashboard).
6. Returning users with finished onboarding go straight to their workspace.
