"use client";

import { RiComputerLine, RiMoonLine, RiSunLine } from "@remixicon/react";
import { useTranslations } from "next-intl";
import { useTheme } from "next-themes";
import { useEffect, useState } from "react";
import { Button } from "@/components/base/buttons/button";
import { cx } from "@/utils/cx";

const modes = [
  { value: "system", icon: RiComputerLine },
  { value: "light", icon: RiSunLine },
  { value: "dark", icon: RiMoonLine },
] as const;

export function Appearance() {
  const t = useTranslations("appearance");
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);

  return (
    <div
      role="group"
      aria-label={t("label")}
      className="inline-flex rounded-full border border-border-button-default bg-background-secondary-default p-1 print:hidden"
    >
      {modes.map(({ value, icon }) => {
        const selected = mounted && theme === value;
        return (
          <Button
            key={value}
            variant="ghost"
            type="button"
            iconOnly
            leadingIcon={icon}
            aria-label={t(value)}
            aria-pressed={selected}
            title={t(value)}
            onClick={() => setTheme(value)}
            className={cx(
              "size-12 rounded-full outline-none focus-visible:ring-2 focus-visible:ring-border-focus-ring",
              selected
                ? "bg-button-ghost-background text-button-ghost-foreground shadow-sm"
                : "bg-transparent text-foreground-icon-secondary hover:bg-background-secondary-hover",
            )}
          />
        );
      })}
    </div>
  );
}
