import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

const tones = {
  default: "bg-muted/10 text-foreground",
  hot: "bg-warning/20 text-warning-foreground",
  warm: "bg-secondary/20 text-foreground",
  dead: "bg-muted/10 text-muted-foreground",
  danger: "bg-destructive/10 text-destructive",
  primary: "bg-primary/10 text-primary",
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
