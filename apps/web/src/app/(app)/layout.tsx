"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import Image from "next/image";
import { useTranslations } from "next-intl";
import { LoadingSkeleton } from "@/components/ui/screen-state";
import {
  CheckSquare,
  Headset,
  IndianRupee,
  LayoutDashboard,
  List,
  MessagesSquare,
  Package,
  Plus,
  Settings,
  Tractor,
  User,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { Appearance } from "@/components/appearance";
import { apiJson } from "@/lib/api";
import { INBOX_CHANGED } from "@/lib/inbox";
import { authStore, decodePrincipal, homeFor, type Principal } from "@/lib/auth";
import { cx } from "@/utils/cx";
import { RiMenuLine } from "@remixicon/react";

type NavKey =
  | "dashboard"
  | "today"
  | "leads"
  | "inbox"
  | "support"
  | "add"
  | "service"
  | "dues"
  | "stock"
  | "parts"
  | "settings"
  | "profile";
type NavItem = {
  href: string;
  key: NavKey;
  Icon: LucideIcon;
  primary?: boolean;
  /** Roles that see it; omitted = every staff role. */
  roles?: string[];
  /** Dropped from the 5-slot mobile bar when it would overflow (still in the sidebar). */
  secondary?: boolean;
};

const LEADS_ROLES = ["owner", "sales", "platform_admin"];
const INBOX_ROLES = ["owner", "sales"];
const SUPPORT_ROLES = ["owner", "sales", "service"];
const allNavItems: NavItem[] = [
  { href: "/dashboard", key: "dashboard", Icon: LayoutDashboard, roles: ["owner"] },
  { href: "/today", key: "today", Icon: CheckSquare },
  { href: "/leads", key: "leads", Icon: List, roles: LEADS_ROLES },
  { href: "/leads/new", key: "add", Icon: Plus, primary: true, roles: LEADS_ROLES },
  { href: "/inbox", key: "inbox", Icon: MessagesSquare, roles: INBOX_ROLES },
  { href: "/support", key: "support", Icon: Headset, roles: SUPPORT_ROLES, secondary: true },
  { href: "/service", key: "service", Icon: Wrench, roles: ["owner", "service"], secondary: true },
  { href: "/dues", key: "dues", Icon: IndianRupee, roles: ["owner", "recovery"], secondary: true },
  { href: "/stock", key: "stock", Icon: Tractor, roles: ["owner", "sales"], secondary: true },
  { href: "/parts", key: "parts", Icon: Package, roles: ["owner", "service"], secondary: true },
  { href: "/settings", key: "settings", Icon: Settings, roles: ["owner"], secondary: true },
  { href: "/profile", key: "profile", Icon: User },
];

const MOBILE_SLOTS = 5;
export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const app = useTranslations("app");
  const nav = useTranslations("nav");
  const [principal, setPrincipal] = useState<Principal | null | undefined>(undefined);
  const [handoffs, setHandoffs] = useState(0);

  useEffect(() => {
    const p = decodePrincipal(authStore.access);
    if (!p || p.exp * 1000 < Date.now()) {
      authStore.clear();
      router.replace("/login");
      return;
    }
    if (p.kind !== "staff" || p.role === "platform_admin") {
      // dealer area is staff-only; farmers / new accounts have their own home
      router.replace(homeFor(p.kind, p.role));
      return;
    }
    setPrincipal(p);
  }, [router]);

  // Chats Riva handed to a human: badge on the Inbox item, refreshed on navigation + every minute.
  const role = principal?.role ?? "";
  useEffect(() => {
    if (!INBOX_ROLES.includes(role)) return;
    let alive = true;
    const tick = () =>
      apiJson.get<{ needs_human: number }>("/v1/inbox/summary")
        .then((r) => alive && setHandoffs(r.needs_human))
        .catch(() => {});
    tick();
    const id = window.setInterval(tick, 60_000);
    window.addEventListener(INBOX_CHANGED, tick);
    return () => {
      alive = false;
      window.clearInterval(id);
      window.removeEventListener(INBOX_CHANGED, tick);
    };
  }, [role, pathname]);

  if (principal === undefined) {
    return <div className="flex h-dvh items-center justify-center bg-background text-muted"><div className="w-full max-w-md px-4"><LoadingSkeleton /></div></div>;
  }

  const navItems = allNavItems.filter((n) => !n.roles || n.roles.includes(principal?.role ?? ""));
  // "/service/123" highlights Service; "/leads/new" is the Add button, not Leads.
  const isActive = (href: string) =>
    pathname === href ||
    (pathname.startsWith(`${href}/`) && !(href === "/leads" && pathname === "/leads/new"));
  const hasMore = navItems.length > MOBILE_SLOTS;
  const mobileItems = hasMore
    ? navItems.filter(item => !item.secondary && item.key !== "profile").slice(0, MOBILE_SLOTS - 1)
    : navItems;
  const moreItems = navItems.filter(item => !mobileItems.includes(item));

  return (
    <div data-dealer-workspace="" className="mx-auto min-h-dvh w-full max-w-screen-2xl bg-background-full text-text-primary pb-24 md:px-6 md:pb-8 lg:px-8">
      <aside className="hidden md:flex md:flex-wrap md:items-center md:gap-3 md:border-b md:border-separator-border md:py-4 print:hidden">
        <div className="flex w-full items-center justify-between gap-2">
          <span className="flex items-center gap-2 text-title-2-semibold"><Image src="/stitch/mark.webp" width={36} height={36} alt="" className="rounded-xl" />{app("name")}</span>
          <Appearance />
        </div>
        <nav className="workspace-nav flex flex-wrap gap-1 p-1">
          {navItems.map(({ href, key, Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={isActive(href) ? "page" : undefined}
              className="flex min-h-12 items-center gap-2 rounded-full px-3 py-2 text-body-2-medium"
            >
              <Icon className="h-5 w-5" /> {nav(key)}
              {key === "inbox" && handoffs > 0 && <CountBadge n={handoffs} className="ml-auto" />}
            </Link>
          ))}
        </nav>
      </aside>
      <main className="min-w-0 flex-1 px-4 pt-4 md:px-0 md:pt-6">
        <div className="mb-4 flex items-center justify-between md:hidden print:hidden"><span className="flex items-center gap-2 text-headline-medium"><Image src="/stitch/mark.webp" width={32} height={32} alt="" className="rounded-xl" />{app("name")}</span><Appearance /></div>
        {children}
      </main>
      <nav className="workspace-nav fixed inset-x-2 bottom-2 z-40 flex items-center justify-around gap-1 p-1 md:hidden print:hidden">
        {mobileItems.map(({ href, key, Icon, primary }) => {
          const active = isActive(href);
          if (primary) {
            return (
              <Link
                key={href}
                href={href}
                className="stitch-action flex size-12 items-center justify-center rounded-full"
                aria-label={nav(key)}
              >
                <Icon className="h-6 w-6" />
              </Link>
            );
          }
          return (
            <Link
              key={href}
              href={href}
              aria-current={active ? "page" : undefined}
              className={cx(
                "relative flex min-w-0 flex-1 flex-col rounded-full items-center gap-0.5 py-1 text-xs",
                active && "font-semibold",
              )}
            >
              <Icon className="h-5 w-5" />
              {key === "inbox" && handoffs > 0 && (
                <CountBadge n={handoffs} className="absolute -top-1 right-2" />
              )}
              {nav(key)}
            </Link>
          );
        })}
        {hasMore && (
          <>
            <button type="button" popoverTarget="dealer-more" className="flex min-h-12 min-w-12 flex-1 flex-col items-center justify-center rounded-full text-caption-1-semibold">
              <RiMenuLine className="size-5" aria-hidden />{nav("more")}
            </button>
            <div id="dealer-more" popover="auto" className="fixed inset-auto end-3 bottom-20 m-0 rounded-3xl border border-border-button-default bg-background-primary-default p-2 text-text-primary shadow-xl">
              {moreItems.map(({ href, key, Icon }) => (
                <Link key={href} href={href} aria-current={isActive(href) ? "page" : undefined}
                  onClick={event => event.currentTarget.closest<HTMLElement>("[popover]")?.hidePopover()}
                  className="flex min-h-12 items-center gap-3 rounded-full px-4 text-body-medium">
                  <Icon className="size-5" aria-hidden />{nav(key)}
                </Link>
              ))}
            </div>
          </>
        )}
      </nav>
    </div>
  );
}

function CountBadge({ n, className }: { n: number; className?: string }) {
  return (
    <span
      data-testid="inbox-badge"
      className={cx(
        "min-w-5 rounded-full bg-accent px-1.5 text-center text-[11px] font-semibold leading-5 text-accent-fg",
        className,
      )}
    >
      {n > 99 ? "99+" : n}
    </span>
  );
}
