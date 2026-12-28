"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { RiPlantLine, RiStore2Line, RiCheckLine } from "@remixicon/react";
import { Button } from "@/components/base/buttons/button";
import { api, ApiError } from "@/lib/api";
import { authStore, decodePrincipal, homeFor } from "@/lib/auth";
import type { TokenPair } from "@/lib/types";
import { Field, Frame, Heading, Next, Problem, type Role } from "./frame";

export function Roles({
  role,
  choose,
}: {
  role: Role | null;
  choose: (role: Role) => void;
}) {
  const t = useTranslations("access");
  return (
    <div
      className="grid grid-cols-2 gap-3"
      role="group"
      aria-label={t("choose")}
    >
      {(["farmer", "dealer"] as const).map((r) => (
        <Button
          key={r}
          variant={role === r ? "ghost" : "secondary"}
          leadingIcon={r === "farmer" ? RiPlantLine : RiStore2Line}
          trailingIcon={role === r ? RiCheckLine : undefined}
          aria-pressed={role === r}
          onClick={() => choose(r)}
          data-testid={"role-" + r}
          className="h-16 min-w-0 rounded-2xl"
        >
          {t(r)}
        </Button>
      ))}
    </div>
  );
}

export function Entry({
  signup,
  initial,
}: {
  signup: boolean;
  initial: Role | null;
}) {
  const router = useRouter();
  const t = useTranslations("access");
  const login = useTranslations("login");
  const [role, setRole] = useState(initial);
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [conflict, setConflict] = useState<string>();
  const number = phone.replace(/\D/g, "").replace(/^(?:91|0)(?=\d{10}$)/, "");
  async function submit() {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const body = { phone: number, ...(sent ? { code } : {}) };
      const response = await api<TokenPair>(
        "/v1/auth/otp/" + (sent ? "verify" : "request"),
        { method: "POST", body: JSON.stringify(body) },
        false,
      );
      if (!sent) {
        setSent(true);
        return;
      }
      authStore.set(response);
      const user = decodePrincipal(response.access_token);
      const destination = homeFor(response.active_kind, user?.role);
      if (response.active_kind === "account") {
        router.replace("/onboarding" + (role ? "?role=" + role : ""));
      } else if (
        role &&
        (role === "farmer") !== (response.active_kind === "farmer")
      ) {
        setConflict(destination);
      } else router.replace(destination);
    } catch (e) {
      setError(
        e instanceof ApiError && e.status === 429
          ? t("limit")
          : e instanceof ApiError && e.code === "invalid_otp"
            ? login("errors.badCode")
            : t("retry"),
      );
    } finally {
      setBusy(false);
    }
  }
  const suffix = role ? "?role=" + role : "";
  return (
    <Frame role={role ?? "farmer"}>
      {conflict ? (
        <>
          <Heading
            title={t("found")}
            hint={t(conflict === "/farm" ? "foundFarmer" : "foundDealer")}
          />
          <Next onClick={() => router.replace(conflict)}>{t("open")}</Next>
          <Button
            variant="secondary"
            onClick={() => {
              authStore.clear();
              setConflict(undefined);
              setSent(false);
              setCode("");
              setPhone("");
            }}
          >
            {login("changeNumber")}
          </Button>
        </>
      ) : (
        <form
          className="space-y-6"
          data-testid="login-card"
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <Heading
            title={sent ? t("verify") : t(signup ? "create" : "welcome")}
            hint={
              sent
                ? login("codeHint", { phone: "+91 " + number })
                : t(signup ? "joinHint" : "loginHint")
            }
          />
          <fieldset disabled={busy} className="min-w-0 space-y-5">
            {!sent ? (
              <>
                <Roles role={role} choose={setRole} />
                <Field
                  type="tel"
                  dir="ltr"
                  inputMode="tel"
                  autoComplete="tel"
                  label={t("phone")}
                  placeholder={login("phonePlaceholder")}
                  value={phone}
                  maxLength={16}
                  onChange={(e) =>
                    setPhone(e.target.value.replace(/[^0-9+ -]/g, ""))
                  }
                  data-testid="login-phone"
                />
                <Next
                  disabled={
                    busy || !/^\d{10}$/.test(number) || (signup && !role)
                  }
                  data-testid="login-send"
                >
                  {busy ? login("sending") : login("sendCode")}
                </Next>
              </>
            ) : (
              <>
                <Field
                  label={t("code")}
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  dir="ltr"
                  maxLength={6}
                  className="text-center tracking-widest"
                  autoFocus
                  value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                  data-testid="login-code"
                />
                <Next
                  disabled={busy || code.length !== 6}
                  data-testid="login-verify"
                >
                  {busy ? login("verifying") : login("verify")}
                </Next>
                <Button
                  className="min-h-12 w-full"
                  variant="secondary"
                  onClick={() => {
                    setSent(false);
                    setCode("");
                    setError("");
                  }}
                >
                  {login("changeNumber")}
                </Button>
              </>
            )}
          </fieldset>
          <Problem message={error} />
          {!sent && (
            <p className="text-center text-headline-regular text-text-secondary">
              {t(signup ? "existing" : "new")}{" "}
              <Link
                className="text-headline-medium text-text-primary underline underline-offset-4"
                href={(signup ? "/login" : "/signup") + suffix}
              >
                {t(signup ? "signIn" : "signUp")}
              </Link>
            </p>
          )}
        </form>
      )}
    </Frame>
  );
}
