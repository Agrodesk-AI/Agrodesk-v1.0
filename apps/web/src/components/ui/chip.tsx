import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function Chip({
  active,
  onClick,
  children,
  testId,
}: {
  active: boolean;
  onClick(): void;
  children: ReactNode;
  testId?: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      data-testid={testId}
      className={cn(
        "button-press-motion min-h-12 rounded-full border px-3 py-1 text-caption-1-semibold",
        active ? "stitch-action border-transparent" : "border-border text-muted",
      )}
    >
      {children}
    </button>
  );
}
