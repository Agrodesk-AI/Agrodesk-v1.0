"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";

/** Small shared pieces for the admin console. */

export function PageHead({ title, count, children }: {
  title: string;
  count?: number;
  children?: React.ReactNode;
}) {
  return (
    <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
      <h1 className="text-title-1-semibold">
        {title}
        {count !== undefined && <span className="ml-2 text-sm font-normal text-muted">({count})</span>}
      </h1>
      {children}
    </div>
  );
}

export function Segmented<T extends string>({ value, options, onChange }: {
  value: T;
  options: { value: T; label: string }[];
  onChange: (v: T) => void;
}) {
  return (
    <div className="flex flex-wrap gap-1 rounded-3xl bg-background-secondary-default p-1">
      {options.map((o) => (
        <button
          key={o.value}
          aria-pressed={value === o.value}
          onClick={() => onChange(o.value)}
          className={cn("min-h-12 rounded-full px-3 py-1 text-body-2-medium", value === o.value ? "stitch-action shadow-sm" : "text-muted")}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** A required-reason action: the note is stored in the audit trail. */
export function ReasonAction({ label, placeholder, variant = "primary", onSubmit, required = true }: {
  label: string;
  placeholder: string;
  variant?: "primary" | "outline" | "danger";
  required?: boolean;
  onSubmit: (note: string) => Promise<unknown>;
}) {
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) {
    return <Button size="sm" variant={variant} onClick={() => setOpen(true)}>{label}</Button>;
  }
  return (
    <div className="flex w-full flex-wrap items-center gap-2">
      <Input className="h-9 min-w-48 flex-1" placeholder={placeholder} value={note} onChange={(e) => setNote(e.target.value)} autoFocus />
      <Button
        size="sm"
        variant={variant}
        disabled={busy || (required && note.trim().length < 3)}
        onClick={async () => {
          setBusy(true);
          setError(null);
          try {
            await onSubmit(note.trim());
            setOpen(false);
            setNote("");
          } catch (e) {
            setError(e instanceof ApiError ? e.code : "failed");
          } finally {
            setBusy(false);
          }
        }}
      >
        {label}
      </Button>
      <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
      {error && <span className="text-xs text-danger">{error}</span>}
    </div>
  );
}

export function when(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}
