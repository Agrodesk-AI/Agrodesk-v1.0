# AgroDesk UI Guide

Status: **active** — approved for implementation on branch `ui/redesign`.

## Design system (UI/UX Pro Max assessment)

**Product type:** Service/Tool hybrid — agricultural CRM for dealers + farmer marketplace.
**Audience:** Rural Indian dealers (desktop+mobile), farmers (mobile-first, low-end Android).
**Style:** Clean Utility / Functional Minimalism — clarity over decoration.

### Why this style

| Factor | Reasoning |
|---|---|
| Product type (service CRM + marketplace) | Needs scannable data density, clear hierarchy, fast interaction — not immersive or playful |
| Audience (mixed tech literacy, rural connectivity) | Minimal decoration = smaller bundles, fewer paint ops, works on low-end devices |
| Multilingual (en/mr/hi) | Clean typography with generous line-height handles Devanagari well |
| shadcn/ui base | shadcn's New York style is already functional minimalism; customise tokens, not structure |

### Anti-patterns to avoid

- Heavy backgrounds (gradients, particles, aurora) on app screens — OK on login/landing only
- Glassmorphism / excessive blur — hurts readability on low-contrast screens common on budget phones
- Decorative-only animation — every motion must convey cause-effect
- Icon-only navigation — always pair with text labels
- Emoji as structural icons — use Lucide (already in deps)

## 1. Colour tokens

Decision: **lime palette** (see DECISIONS.md). Replaces the E3 emerald `#1F4D2B`.

### Semantic tokens (CSS custom properties)

```
--background:        #FAFAF7      page background
--surface:           #FFFFFF      cards, inputs
--foreground:        #1F2A05      primary text (forest-900)
--muted:             #6B7280      secondary text
--muted-foreground:  #9CA3AF      placeholder text
--border:            #E5E7EB      default borders
--ring:              #3D520B      focus rings

--primary:           #3D520B      buttons, active nav (forest-700; 8.7:1 on white)
--primary-foreground:#FFFFFF      text on primary

--secondary:         #8FB61F      chart bars, icons, borders (lime-500)
--secondary-foreground:#1F2A05   text on secondary

--accent:            #B4D944      bright CTA background (lime-400; 9.3:1 with forest-900 text)
--accent-foreground: #1F2A05      text on accent

--destructive:       #C0392B      errors, destructive actions
--destructive-foreground:#FFFFFF

--warning:           #F2A900      alerts, hot leads, overdue
--warning-foreground:#1A1A1A

--highlight:         #F1FBD3      soft panel highlight (lime-50)
--chip:              #D6EE8D      chip backgrounds, text on dark cards (lime-200)
```

### Gradient (KPI filled card, dark card)
```
--gradient-dark: linear-gradient(135deg, #1F2A05, #3D520B)
```

### Contrast check

| Pair | Ratio | WCAG AA |
|---|---|---|
| forest-700 on white | 8.7:1 | pass (normal text) |
| forest-900 on lime-400 | 9.3:1 | pass (normal text) |
| forest-500 on white | 4.4:1 | pass (large text only) |
| lime-500 on white | 2.4:1 | fail — borders/icons only, never text |
| white on forest-900 | 16.3:1 | pass |
| forest-900 on lime-50 | 14.8:1 | pass |

### Dark mode (deferred)
Not in MVP. When added: use desaturated/lighter tonal variants of the lime palette, test contrast separately.

## 2. Typography

| Role | Font | Weight | Size | Line-height |
|---|---|---|---|---|
| Headings | Noto Sans | 600–700 | 18–32px | 1.3 |
| Body | Noto Sans | 400 | 16px (mobile), 14–16px (desktop) | 1.5–1.6 |
| Labels | Noto Sans | 500 | 14px | 1.4 |
| Numbers / data | Noto Sans (tabular) | 500–600 | 14–24px | 1.2 |

Both **Noto Sans** and **Noto Sans Devanagari** via `next/font/google` with `display: 'swap'`.

Scale: 12 / 14 / 16 / 18 / 24 / 32 (6-step).

## 3. Spacing & layout

- 4px base, 8px grid (4 / 8 / 12 / 16 / 24 / 32 / 48)
- Max content width: `max-w-7xl` (80rem)
- Card radius: `rounded-xl` (12px) — matches existing button radius
- Breakpoints: 375 / 640 / 768 / 1024 / 1440
- Z-index scale: 0 / 10 (cards) / 20 (dropdown) / 30 (sticky nav) / 40 (sheet/drawer) / 50 (modal) / 100 (toast)

## 4. Component map (shadcn + custom)

### From shadcn (install via `npx shadcn@latest add <name>`)

| Component | Used in |
|---|---|
| sidebar | App shell (desktop), collapsible |
| card | KPI cards, lead cards, reminder |
| button | Everywhere — keep `primary`, `secondary`, `outline`, `ghost`, `danger` variants |
| badge | Lead status, trust badges |
| avatar | Staff list, farmer profile |
| input | Forms, search |
| sheet | Outcome sheet, quick-add, mobile nav |
| table | Leads list, dues, stock |
| tooltip | Icon explanations |
| skeleton | Loading states |
| dialog | Confirmations |
| dropdown-menu | Overflow actions |
| tabs | Dashboard sections |
| select | Filters |
| textarea | Notes |
| separator | Section dividers |

### Custom components

| Component | Notes |
|---|---|
| KPI card | Filled (gradient dark) and outlined variants; CountUp animation on numbers |
| Pill bar chart | CSS-only horizontal bars, hatched pattern for secondary series |
| Half gauge | Small SVG, response rate |
| Bottom tab bar | Mobile nav, 5 items max, 48px touch targets |
| Farmer feature tiles | 2x2 grid on farmer home |

### React Bits (accents only)

| Component | Where | Notes |
|---|---|---|
| CountUp | KPI numbers | Adds `motion` dep; check `prefers-reduced-motion` |
| Aurora | Login/landing background only | WebGL — skip on `prefers-reduced-motion` and low-end (check `navigator.hardwareConcurrency <= 2`) |
| AnimatedContent | Landing page sections | Adds `gsap`; landing-only bundle |

### Not on app screens
MagicBento, cursor effects, heavy particle backgrounds — landing/marketing only.

## 5. Owner dashboard map (`/dashboard`)

| Donezo block | AgroDesk content |
|---|---|
| Sidebar MENU / GENERAL | MENU: Dashboard, Today, Leads, Inbox, Service, Dues, Stock, Parts. GENERAL: Settings, Profile |
| Add Project / Import | Add lead / Import leads |
| 4 KPI cards (first filled gradient) | open_leads, new_today, won_mtd, overdue |
| Second KPI row (outline cards) | workshop_pending, dues_outstanding, low_stock_alerts, parts_on_order |
| Pill bar chart | sources_mtd or pipeline (hatched = secondary series) |
| Reminder card | Oldest overdue lead + "Open lead" button |
| Project list | Overdue leads / needs attention (table) |
| Team Collaboration | Per-staff: open, overdue, done today |
| Half gauge | guide.response_rate_30d |
| Dark timer card | Daily brief: time and on/off |

## 6. Mobile (360px)

- Sidebar → bottom tab bar (existing pattern)
- KPIs: 2×2 grid
- Everything else: single column stack
- Today screen: simple lead cards, no charts, target < 200 KB JS
- Farmer home: greeting, 2×2 feature tiles, sticky chat bar with mic, above tab bar
- Touch targets: **48px minimum** (up from current 44px per Apple HIG + Material 48dp)
- `min-h-dvh` instead of `100vh` on mobile

## 7. Accessibility checklist

- [ ] Colour contrast ≥ 4.5:1 for all text (see §1 table)
- [ ] Focus rings: 2px `--ring` colour on all interactive elements
- [ ] `aria-label` on icon-only buttons
- [ ] Keyboard tab order matches visual order
- [ ] `prefers-reduced-motion`: disable CountUp animation, skip Aurora, reduce transitions to opacity-only
- [ ] Heading hierarchy: h1 → h2 → h3, no skips
- [ ] Form labels: visible `<label>` on every input (not placeholder-only)
- [ ] Error messages below the field with `aria-live="polite"`
- [ ] Toasts: auto-dismiss 4s, `aria-live="polite"`, no focus steal
- [ ] Skeleton loading for any fetch > 300ms

## 8. Animation rules

| Type | Duration | Easing | Notes |
|---|---|---|---|
| Button press | 150ms | ease-out | Scale 0.97 → 1.0 |
| Sheet open | 250ms | ease-out | Slide up from bottom |
| Sheet close | 180ms | ease-in | Exit faster than enter |
| Page transition | 200ms | ease-out | Opacity crossfade |
| CountUp | 400ms | spring | Numbers only; skip if reduced-motion |
| Skeleton shimmer | 1.5s loop | linear | CSS only |

All animations must be interruptible. No animation blocks user input.

## 9. Setup order

1. ~~Commit current work, create branch `ui/redesign`.~~ (this branch)
2. **Stay on Tailwind v3** (browser compat for rural Android). shadcn@latest works on v3.
3. Set `cssVariables: true` in `components.json`.
4. Add `registries` for React Bits.
5. Put colour tokens in CSS custom properties in `globals.css`.
6. Load Noto Sans + Noto Sans Devanagari with `next/font/google`.
7. Update touch targets to 48px.
8. Add shadcn components one at a time (keep `primary` and `danger` button variants).
9. Build order: shell → dashboard → Today → leads → farmer home → React Bits accents last.
10. Test each at 360×800 and desktop, in en/mr/hi.

## 10. Sources

- UI/UX Pro Max skill (style: Clean Utility, product: Service CRM + Marketplace)
- https://reactbits.dev/get-started/mcp
- https://ui.shadcn.com/docs/mcp
- https://v3.shadcn.com/docs/installation/next
- https://tailwindcss.com/docs/compatibility
- https://github.com/DavidHDev/react-bits
