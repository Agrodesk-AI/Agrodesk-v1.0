import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

const tones = {
  default: "bg-white/5 text-text",
  hot: "bg-accent/20 text-accent",
  warm: "bg-secondary/20 text-secondary",
  dead: "bg-white/10 text-muted",
  danger: "bg-danger/15 text-danger",
  primary: "bg-primary/15 text-primary",
} as const;

export function Badge({
  tone = "default",
  className,
  ...rest
}: HTMLAttributes<HTMLSpanElement> & { tone?: keyof typeof tones }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        tones[tone],
        className,
      )}
      {...rest}
    />
  );
}
