import { ApiError } from "./api";

type T = ((key: string) => string) & { has(key: string): boolean };

/** Localised message for an API error code under `err.*`, else the generic fallback. */
export function errText(t: T, e: unknown, fallbackKey = "saveFailed"): string {
  if (e instanceof ApiError) {
    const key = `err.${e.code.split(":")[0]}`;
    if (t.has(key)) return t(key);
  }
  return t(fallbackKey);
}
