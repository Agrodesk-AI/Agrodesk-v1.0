import { forwardRef, type InputHTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  function Input({ className, ...rest }, ref) {
    return (
      <input
        ref={ref}
        className={cn(
          "h-12 w-full rounded-xl border border-border-button-default bg-background-primary-default px-4 text-headline-regular outline-none placeholder:text-muted focus-visible:ring-2 focus-visible:ring-border-focus-ring",
          className,
        )}
        {...rest}
      />
    );
  },
);
