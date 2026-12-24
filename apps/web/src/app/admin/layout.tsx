"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Flag, LogOut, Scale, ShieldCheck, Store, type LucideIcon } from "lucide-react";
import { authStore, decodePrincipal, homeFor } from "@/lib/auth";
import { cn } from "@/lib/utils";

// Internal ops console: English-only until the ops team asks otherwise.
const items: { href: string; label: string; Icon: LucideIcon }[] = [
  { href: "/admin/moderation", label: "Moderation", Icon: Flag },
  { href: "/admin/appeals", label: "Appeals", Icon: Scale },
  { href: "/admin/dealers", label: "Dealers", Icon: Store },
  { href: "/admin/disputes", label: "Disputes", Icon: Scale },
  { href: "/admin/trust", label: "Trust", Icon: ShieldCheck },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [ok, setOk] = useState(false);

  useEffect(() => {
    const p = decodePrincipal(authStore.access);
    if (!p || p.exp * 1000 < Date.now()) {
      authStore.clear();
      router.replace("/login");
      return;
    }
    if (p.role !== "platform_admin") {
      router.replace(homeFor(p.kind, p.role));
      return;
    }
    setOk(true);
  }, [router]);

  if (!ok) return <div className="flex h-dvh items-center justify-center text-muted">…</div>;

  return (
    <div className="mx-auto min-h-dvh w-full max-w-6xl md:flex md:gap-6">
      <aside className="border-b border-border px-4 py-3 md:w-52 md:border-b-0 md:py-6">
        <div className="mb-3 hidden text-lg font-semibold md:block">Agrodesk Admin</div>
        <nav className="flex gap-1 overflow-x-auto md:flex-col">
          {items.map(({ href, label, Icon }) => (
            <Link
              key={href}
              href={href}
              className={cn(
                "flex shrink-0 items-center gap-2 rounded-xl px-3 py-2 text-sm hover:bg-black/5",
                pathname.startsWith(href) && "bg-primary/10 text-primary",
              )}
            >
              <Icon className="h-4 w-4" /> {label}
            </Link>
          ))}
          <button
            onClick={() => {
              authStore.clear();
              router.replace("/login");
            }}
            className="flex shrink-0 items-center gap-2 rounded-xl px-3 py-2 text-sm text-muted hover:bg-black/5 md:mt-4"
          >
            <LogOut className="h-4 w-4" /> Sign out
          </button>
        </nav>
      </aside>
      <main className="flex-1 px-4 py-4 md:py-6">{children}</main>
    </div>
  );
}
