"use client";

import { RiCloseLine } from "@remixicon/react";
import { Button } from "@/components/base/buttons/button";
import { ScrollFade, useScrollFade } from "@/components/foundations/scroll-fade/scroll-fade";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { useEffect, useRef } from "react";

interface Props {
  open: boolean;
  onOpenChange(open: boolean): void;
  title: string;
  children: ReactNode;
}

export function Sheet({ open, onOpenChange, title, children }: Props) {
  const t = useTranslations("common");
  const { progress, onScroll, reset } = useScrollFade();
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (!open) {
      reset();
      return;
    }
    const element = dialog.current;
    const trigger = document.activeElement;
    element?.showModal();
    return () => {
      element?.close();
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus({ preventScroll: true });
    };
  }, [open, reset]);

  if (!open) return null;
  return (
    <dialog ref={dialog} aria-label={title} onCancel={event => { event.preventDefault(); onOpenChange(false); }}
      className="fixed inset-0 m-0 flex h-dvh max-h-none w-full max-w-none items-end bg-transparent p-0 sm:items-center sm:justify-center backdrop:bg-transparent">
      <div
        className="absolute inset-0 bg-overlay/55"
        onClick={() => onOpenChange(false)}
        aria-hidden
      />
      <div data-sheet-panel className="relative z-10 flex max-h-[95dvh] w-full max-w-md flex-col rounded-t-3xl bg-background-primary-default text-text-primary shadow-xl sm:rounded-3xl">
        <div className="flex shrink-0 items-center justify-between gap-2 px-5 pt-3">
          <h3 className="text-title-3-semibold">{title}</h3>
          <Button
            type="button"
            variant="ghost"
            iconOnly
            leadingIcon={RiCloseLine}
            className="size-12 rounded-full"
            onClick={() => onOpenChange(false)}
            aria-label={t("close")}
          />
        </div>
        <div className="relative flex min-h-0 flex-col">
          <ScrollFade progress={progress} />
          <div
            onScroll={onScroll}
            tabIndex={0}
            role="region"
            aria-label={title}
            className="overflow-y-auto overscroll-contain px-5 pb-5 pt-3 outline-none focus-visible:ring-2 focus-visible:ring-border-focus-ring"
          >
            {children}
          </div>
        </div>
      </div>
    </dialog>
  );
}
