"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { LoadingSkeleton } from "@/components/ui/screen-state";
import { Appearance } from "@/components/appearance";
import { Home, LifeBuoy, Tractor, User, Users, type LucideIcon } from "lucide-react";
import { authStore, decodePrincipal, homeFor } from "@/lib/auth";
import { cx } from "@/utils/cx";
import Image from "next/image";

const items: { href: string; key: "home" | "community" | "rent" | "support" | "profile"; Icon: LucideIcon }[] = [
  { href: "/farm", key: "home", Icon: Home },
  { href: "/farm/community", key: "community", Icon: Users },
  { href: "/farm/rent", key: "rent", Icon: Tractor },
  { href: "/farm/support", key: "support", Icon: LifeBuoy },
  { href: "/farm/profile", key: "profile", Icon: User },
];

/** Farmer-mode shell. Dealer tokens are bounced to their own home. */
export default function FarmLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const t = useTranslations("farmNav");
  const app = useTranslations("app");
  const wide = ["/farm", "/farm/buy", "/farm/rent", "/farm/catalogue", "/farm/community"].includes(pathname);
  const [ok, setOk] = useState(false);

  useEffect(() => {
    const p = decodePrincipal(authStore.access);
    if (!p || p.exp * 1000 < Date.now()) {
      authStore.clear();
      router.replace("/login");
      return;
    }
    if (p.kind !== "farmer") {
      router.replace(homeFor(p.kind, p.role));
      return;
    }
    setOk(true);
  }, [router]);

  if (!ok) return <div className="flex h-dvh items-center justify-center text-muted"><div className="w-full max-w-md px-4"><LoadingSkeleton /></div></div>;

  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-7xl flex-col pb-24 md:px-6 md:pb-8">
      <header className="flex items-center justify-end gap-2 px-4 pt-2 print:hidden">
        <span className="me-auto flex items-center gap-1 text-title-3-semibold text-text-primary">
          <Image src="/stitch/mark.webp" width={36} height={36} alt="" className="rounded-xl" />{app("name")}
        </span>
        <Appearance />
      </header>
      <main className={cx("mx-auto w-full px-4 pt-4 md:order-3 md:pt-6", wide ? "max-w-7xl" : "max-w-3xl")}>{children}</main>
      <nav className="workspace-nav fixed inset-x-2 bottom-2 z-40 flex items-center justify-around p-1 md:static md:order-2 md:mx-auto md:mt-2 md:w-fit md:gap-1">
        {items.map(({ href, key, Icon }) => (
          <Link
            key={href}
            href={href}
            aria-current={(pathname === href || (href !== "/farm" && pathname.startsWith(href + "/"))) ? "page" : undefined}
            className="flex min-h-12 min-w-12 flex-col items-center justify-center gap-1 rounded-full px-1 md:flex-row md:gap-2 md:px-4 text-caption-1-semibold outline-none focus-visible:ring-2 focus-visible:ring-border-focus-ring"
          >
            <Icon className="h-5 w-5" />
            {t(key)}
          </Link>
        ))}
      </nav>
    </div>
  );
}
