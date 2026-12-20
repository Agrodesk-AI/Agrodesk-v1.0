"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { LoadingSkeleton } from "@/components/ui/screen-state";
import {
  CheckSquare,
  Headset,
  IndianRupee,
  LayoutDashboard,
  List,
  MessagesSquare,
  Moon,
  Package,
  Plus,
  Settings,
  Sun,
  Tractor,
  User,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiJson } from "@/lib/api";
import { INBOX_CHANGED } from "@/lib/inbox";
import { authStore, decodePrincipal, homeFor, type Principal } from "@/lib/auth";
import { cn } from "@/lib/utils";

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
const THEME_KEY = "agrodesk.dealerTheme";
type DealerTheme = "dark" | "light";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const nav = useTranslations("nav");
  const [principal, setPrincipal] = useState<Principal | null | undefined>(undefined);
  const [handoffs, setHandoffs] = useState(0);
  const [theme, setTheme] = useState<DealerTheme>("dark");

  useEffect(() => {
    if (localStorage.getItem(THEME_KEY) === "light") setTheme("light");
  }, []);

  useEffect(() => {
    document.documentElement.dataset.dealerTheme = theme;
    return () => { delete document.documentElement.dataset.dealerTheme; };
  }, [theme]);

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    localStorage.setItem(THEME_KEY, next);
    setTheme(next);
  }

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
    return <div data-dealer-theme={theme} className="flex h-dvh items-center justify-center bg-background text-muted"><div className="w-full max-w-md px-4"><LoadingSkeleton /></div></div>;
  }

  const navItems = allNavItems.filter((n) => !n.roles || n.roles.includes(principal?.role ?? ""));
  // "/service/123" highlights Service; "/leads/new" is the Add button, not Leads.
  const isActive = (href: string) =>
    pathname === href ||
    (pathname.startsWith(`${href}/`) && !(href === "/leads" && pathname === "/leads/new"));
  const mobileItems =
    navItems.length > MOBILE_SLOTS ? navItems.filter((n) => !n.secondary) : navItems;

  const themeControl = (
    <Button
      aria-label={nav("darkMode")}
      aria-pressed={theme === "dark"}
      className="h-12 w-12 p-0 md:h-10 md:w-10"
      onClick={toggleTheme}
      title={nav("darkMode")}
      type="button"
      variant="outline"
    >
      {theme === "dark" ? <Sun aria-hidden className="h-5 w-5" /> : <Moon aria-hidden className="h-5 w-5" />}
    </Button>
  );

  return (
    <div data-dealer-theme={theme} className="mx-auto min-h-dvh w-full max-w-5xl bg-background text-foreground pb-20 md:flex md:gap-6 md:pb-6">
      <aside className="hidden md:block md:w-56 md:py-6 print:hidden">
        <div className="mb-6 flex items-center justify-between gap-2 px-3">
          <span className="text-lg font-semibold">Agrodesk</span>
          {themeControl}
        </div>
        <nav className="space-y-1">
          {navItems.map(({ href, key, Icon }) => (
            <Link
              key={href}
              href={href}
              className={cn(
                "flex items-center gap-3 rounded-xl px-3 py-2 text-sm hover:bg-subtle",
                isActive(href) && "bg-primary/10 text-primary",
              )}
            >
              <Icon className="h-5 w-5" /> {nav(key)}
              {key === "inbox" && handoffs > 0 && <CountBadge n={handoffs} className="ml-auto" />}
            </Link>
          ))}
        </nav>
      </aside>
      <main className="min-w-0 flex-1 px-4 pt-4 md:px-0 md:pt-6">
        <div className="mb-2 flex justify-end md:hidden print:hidden">{themeControl}</div>
        {children}
      </main>
      <nav className="fixed inset-x-0 bottom-0 z-40 flex items-center justify-around border-t border-border bg-surface px-2 py-2 md:hidden print:hidden">
        {mobileItems.map(({ href, key, Icon, primary }) => {
          const active = isActive(href);
          if (primary) {
            return (
              <Link
                key={href}
                href={href}
                className="-mt-6 flex h-14 w-14 items-center justify-center rounded-full bg-primary text-primary-fg shadow-lg"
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
              className={cn(
                "relative flex min-w-14 flex-col items-center gap-0.5 py-1 text-xs",
                active ? "text-primary" : "text-muted",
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
      </nav>
    </div>
  );
}

function CountBadge({ n, className }: { n: number; className?: string }) {
  return (
    <span
      data-testid="inbox-badge"
      className={cn(
        "min-w-5 rounded-full bg-accent px-1.5 text-center text-[11px] font-semibold leading-5 text-accent-fg",
        className,
      )}
    >
      {n > 99 ? "99+" : n}
    </span>
  );
}
