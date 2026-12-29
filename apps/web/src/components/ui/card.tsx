import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export function Card({ className, ...rest }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div data-card=""
      className={cn(
        "min-w-0 rounded-3xl border border-border-button-default bg-background-primary-default p-4 shadow-sm",
        className,
      )}
      {...rest}
    />
  );
}
