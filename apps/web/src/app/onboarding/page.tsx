"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { Button } from "@/components/base/buttons/button";
import {
  LocationPicker,
  type LocationValue,
} from "@/components/location-picker";
import {
  Frame,
  Heading,
  Next,
  Problem,
  Field,
  type Role,
} from "@/components/account/frame";
import { Roles } from "@/components/account/entry";
import { DealerSetup, type Status } from "@/components/account/dealer";
import { authStore, decodePrincipal } from "@/lib/auth";
import { apiJson, ApiError } from "@/lib/api";
import { useLocaleCtx } from "@/lib/i18n/provider";
import { FARMER_LANGUAGES, uiLocaleFor } from "@/lib/languages";
import type { TokenPair } from "@/lib/types";

export default function Onboarding() {
  const router = useRouter();
  const t = useTranslations("access");
  const [role, choose] = useState<Role | null>(null);
  const [stage, setStage] = useState<"loading" | "error" | "choose" | Role>(
    "loading",
  );
  const [status, setStatus] = useState<Status>();
  const [attempt, retry] = useState(0);
  const [legacy, setLegacy] = useState(false);
  useEffect(() => {
    let live = true;
    const user = decodePrincipal(authStore.access);
    if (!user || user.exp * 1000 <= Date.now()) {
      router.replace("/login");
      return;
    }
    if (user.kind === "farmer") {
      router.replace("/farm");
      return;
    }
    if (user.kind === "staff") {
      setLegacy(true);
      choose("farmer");
      setStage("farmer");
      return;
    }
    const hint = new URLSearchParams(location.search).get("role");
    choose(hint === "dealer" || hint === "farmer" ? hint : null);
    apiJson
      .get<Status>("/v1/onboarding/status")
      .then((s) => {
        if (live) {
          choose("dealer");
          setStatus(s);
          setStage("dealer");
        }
      })
      .catch((e) => {
        if (!live) return;
        if (e instanceof ApiError && e.status === 401) {
          router.replace("/login");
          return;
        }
        setStage(
          e instanceof ApiError && e.code === "no_onboarding_dealer"
            ? "choose"
            : "error",
        );
      });
    return () => {
      live = false;
    };
  }, [router, attempt]);
  function back() {
    if (legacy) router.back();
    else setStage("choose");
  }
  return (
    <Frame role={role ?? "farmer"}>
      {stage === "loading" && <p role="status">{t("loading")}</p>}
      {stage === "error" && (
        <>
          <Problem message={t("retry")} />
          <Next
            onClick={() => {
              setStage("loading");
              retry((n) => n + 1);
            }}
          >
            {t("again")}
          </Next>
        </>
      )}
      {stage === "choose" && (
        <>
          <Heading title={t("choose")} hint={t("confirm")} />
          <Roles role={role} choose={choose} />
          {role === "dealer" && (
            <p className="text-headline-regular text-text-secondary">
              {t("staff")}
            </p>
          )}
          <Next
            data-testid="confirm-role"
            disabled={!role}
            onClick={() => role && setStage(role)}
          >
            {t("next")}
          </Next>
        </>
      )}
      {stage === "farmer" && <FarmerSetup back={back} />}
      {stage === "dealer" && <DealerSetup initial={status} back={back} />}
      <Button
        variant="secondary"
        className="min-h-12 w-full"
        onClick={() => {
          authStore.clear();
          router.replace("/login");
        }}
      >
        {t("switch")}
      </Button>
    </Frame>
  );
}

function FarmerSetup({ back }: { back: () => void }) {
  const router = useRouter();
  const t = useTranslations("onboarding");
  const a = useTranslations("access");
  const { locale, setLocale } = useLocaleCtx();
  const [language, pick] = useState<string>(locale);
  const [name, setName] = useState("");
  const [dob, setDob] = useState("");
  const [loc, setLoc] = useState<LocationValue>({
    tehsil_id: null,
    village_id: null,
  });
  const [area, setArea] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit() {
    setError("");
    if (!area) {
      const now = new Date();
      const limit = new Date(
        now.getFullYear() - 18,
        now.getMonth(),
        now.getDate(),
      );
      if (new Date(dob + "T00:00:00") > limit) {
        setError(t("errors.age_gate"));
        return;
      }
      setArea(true);
      return;
    }
    if (!loc.tehsil_id || busy) return;
    setBusy(true);
    try {
      const tokens = await apiJson.post<TokenPair>("/v1/farmer/onboard", {
        display_name: name.trim(),
        language,
        dob,
        ...loc,
      });
      authStore.set(tokens);
      router.replace("/farm");
    } catch (e) {
      const code = e instanceof ApiError ? e.code : "generic";
      setError(
        t(
          "errors." +
            ([
              "age_gate",
              "village_not_in_tehsil",
              "unknown_tehsil",
              "already_onboarded",
            ].includes(code)
              ? code
              : "generic"),
        ),
      );
      if (code === "age_gate") setArea(false);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form
      className="space-y-5"
      data-testid="onboarding-card"
      onSubmit={(e) => {
        e.preventDefault();
        void submit();
      }}
    >
      <p className="text-body-medium text-text-secondary">
        {a("step", { at: area ? 2 : 1, total: 2 })}
      </p>
      <Heading
        title={area ? t("location") : a("about")}
        hint={area ? a("areaHint") : t("subtitle")}
      />
      {!area ? (
        <>
          <Field
            label={t("name")}
            value={name}
            autoComplete="name"
            maxLength={200}
            onChange={(e) => setName(e.target.value)}
            data-testid="onb-name"
          />
          <Field
            label={t("dob")}
            type="date"
            value={dob}
            onChange={(e) => {
              setDob(e.target.value);
              setError("");
            }}
            data-testid="onb-dob"
          />
          <p className="text-body-regular text-text-secondary">
            {t("dobHint")}
          </p>
          <fieldset className="flex flex-wrap gap-2">
            <legend className="mb-2 text-headline-medium">
              {t("language")}
            </legend>
            {FARMER_LANGUAGES.map((l) => (
              <Button
                key={l.code}
                className="min-h-11 rounded-full"
                variant={l.code === language ? "ghost" : "secondary"}
                aria-pressed={l.code === language}
                onClick={() => {
                  pick(l.code);
                  setLocale(uiLocaleFor(l.code));
                }}
              >
                {l.label}
              </Button>
            ))}
          </fieldset>
        </>
      ) : (
        <LocationPicker lang={language} onChange={setLoc} />
      )}
      <Problem message={error} />
      <Next
        data-testid="onb-submit"
        disabled={busy || (area ? !loc.tehsil_id : !name.trim() || !dob)}
      >
        {busy ? t("saving") : area ? a("finish") : a("next")}
      </Next>
      <Button
        variant="secondary"
        disabled={busy}
        className="min-h-12 w-full"
        onClick={() => {
          setError("");
          if (area) {
            setArea(false);
            setLoc({ tehsil_id: null, village_id: null });
          } else back();
        }}
      >
        {a("back")}
      </Button>
    </form>
  );
}
