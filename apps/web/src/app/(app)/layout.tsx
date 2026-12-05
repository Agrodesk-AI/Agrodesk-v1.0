"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import { useTranslations } from "next-intl";
import {
  BarChart3,
  CheckSquare,
  List,
  Plus,
  User,
  Settings,
  Search,
  Bell,
  Tractor,
  type LucideIcon,
} from "lucide-react";
import { authStore, decodePrincipal, homeFor, type Principal } from "@/lib/auth";
import { cn } from "@/lib/utils";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";

type NavItem = {
  href: string;
  key: "dashboard" | "today" | "leads" | "add" | "profile";
  Icon: LucideIcon;
  primary?: boolean;
};

const navItems: NavItem[] = [
  { href: "/dashboard", key: "dashboard", Icon: BarChart3 },
  { href: "/today", key: "today", Icon: CheckSquare },
  { href: "/leads", key: "leads", Icon: List },
  { href: "/leads/new", key: "add", Icon: Plus, primary: true },
  { href: "/profile", key: "profile", Icon: User },
];

function IconRailLink({
  href,
  label,
  Icon,
  active,
}: {
  href: string;
  label: string;
  Icon: LucideIcon;
  active: boolean;
}) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Link
          href={href}
          className={cn(
            "group flex h-11 w-11 items-center justify-center rounded-xl transition-all duration-200 ease-spring",
            active
              ? "bg-primary text-primary-fg ring-2 ring-lime-200 shadow-sm"
              : "text-primary-fg/70 hover:bg-white/10 hover:text-primary-fg",
          )}
          aria-label={label}
        >
          <Icon
            className={cn(
              "h-5 w-5 transition-transform duration-300",
              !active && "group-hover:animate-wiggle",
            )}
            strokeWidth={active ? 2.25 : 1.75}
          />
        </Link>
      </TooltipTrigger>
      <TooltipContent side="right" sideOffset={12}>
        {label}
      </TooltipContent>
    </Tooltip>
  );
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const nav = useTranslations("nav");
  const [principal, setPrincipal] = useState<Principal | null | undefined>(
    undefined,
  );

  useEffect(() => {
    const p = decodePrincipal(authStore.access);
    if (!p || p.exp * 1000 < Date.now()) {
      authStore.clear();
      router.replace("/login");
      return;
    }
    if (p.kind !== "staff") {
      router.replace(homeFor(p.kind));
      return;
    }
    setPrincipal(p);
  }, [router]);

  if (principal === undefined) {
    return (
      <div className="flex h-dvh items-center justify-center text-muted">
        …
      </div>
    );
  }

  const initials = "AD";

  return (
    <TooltipProvider delayDuration={200}>
      <div className="min-h-dvh w-full lg:flex lg:gap-gutter-lg">
        {/* Desktop icon rail — 64px wide, forest green */}
        <aside className="fixed inset-y-0 left-0 z-50 hidden w-rail-w flex-col items-center bg-primary py-4 lg:flex">
          {/* Logo */}
          <Link
            href="/dashboard"
            className="mb-6 flex h-10 w-10 items-center justify-center rounded-xl bg-white/10"
            aria-label="Agrodesk home"
          >
            <Tractor className="h-5 w-5 text-lime-300" strokeWidth={2} />
          </Link>

          {/* Primary nav */}
          <nav className="flex flex-1 flex-col items-center gap-2">
            {navItems
              .filter((item) => !item.primary)
              .map(({ href, key, Icon }) => (
                <IconRailLink
                  key={href}
                  href={href}
                  label={nav(key)}
                  Icon={Icon}
                  active={pathname.startsWith(href)}
                />
              ))}
          </nav>

          {/* Bottom: settings + avatar */}
          <div className="flex flex-col items-center gap-2">
            <Tooltip>
              <TooltipTrigger asChild>
                <button
                  className="flex h-11 w-11 items-center justify-center rounded-xl text-primary-fg/70 transition-colors hover:bg-white/10 hover:text-primary-fg"
                  aria-label="Settings"
                >
                  <Settings className="h-5 w-5" strokeWidth={1.75} />
                </button>
              </TooltipTrigger>
              <TooltipContent side="right" sideOffset={12}>
                Settings
              </TooltipContent>
            </Tooltip>

            <Avatar className="h-9 w-9 border-2 border-lime-400 text-xs">
              <AvatarFallback className="bg-forest-800 text-lime-200 text-[11px] font-medium">
                {initials}
              </AvatarFallback>
            </Avatar>
          </div>
        </aside>

        {/* Main content area */}
        <main className="flex-1 px-4 pb-20 pt-4 lg:ml-rail-w lg:px-gutter-lg lg:pb-6 lg:pt-6">
          <div className="mx-auto max-w-dashboard">{children}</div>
        </main>

        {/* Mobile bottom nav — unchanged */}
        <nav className="fixed inset-x-0 bottom-0 z-40 flex items-center justify-around border-t border-border bg-surface px-2 py-2 lg:hidden">
          {navItems.map(({ href, key, Icon, primary }) => {
            const active = pathname === href || pathname.startsWith(href + "/");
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
                  "flex min-w-14 flex-col items-center gap-0.5 py-1 text-xs",
                  active ? "text-primary" : "text-muted",
                )}
              >
                <Icon className="h-5 w-5" />
                {nav(key)}
              </Link>
            );
          })}
        </nav>
      </div>
    </TooltipProvider>
  );
}
