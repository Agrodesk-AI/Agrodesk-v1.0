type T = ((key: string, v?: Record<string, string | number>) => string) & { has(key: string): boolean };

/** Plain-language label for a Mitra handoff / run reason ("intent:price_or_discount",
 *  "output_guard:price_promise", "llm_error:timeout" …). Unknown codes show as-is. */
export function reasonText(t: T, reason: string | null | undefined): string {
  if (!reason) return "";
  const full = `reason.${reason.replace(/:/g, "_")}`;
  if (t.has(full)) return t(full);
  const head = `reason.${reason.split(":")[0]}`;
  if (t.has(head)) return t(head);
  return reason;
}

/** One random key per send attempt; the API dedupes retries of the same send. */
export function newClientKey(): string {
  const c = globalThis.crypto;
  if (c?.randomUUID) return c.randomUUID().replace(/-/g, "");
  return `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 12)}`;
}

/** Nav badge listens for this after a take-over / resume / reply changes ownership. */
export const INBOX_CHANGED = "agrodesk:inbox-changed";
export function notifyInboxChanged(): void {
  window.dispatchEvent(new Event(INBOX_CHANGED));
}
