"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { RiCheckLine, RiCloseLine } from "@remixicon/react";
import { Button } from "@/components/base/buttons/button";
import {
  LocationPicker,
  type LocationValue,
} from "@/components/location-picker";
import { apiJson, ApiError } from "@/lib/api";
import { useLocaleCtx } from "@/lib/i18n/provider";
import { Field, Heading, Next, Problem } from "./frame";

export type Status = {
  name: string;
  onboarding_status: string;
  setup_checklist: {
    contact_hours: boolean;
    service_areas: boolean;
    rejection_reason?: string;
  };
};
const days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const steps = [
  "shop",
  "hours",
  "areas",
  "review",
  "waiting",
  "approved",
] as const;

export function DealerSetup({
  initial,
  back,
}: {
  initial?: Status;
  back: () => void;
}) {
  const { locale } = useLocaleCtx();
  const t = useTranslations("access");
  const saved = initial?.setup_checklist;
  const [step, go] = useState(
    !initial
      ? 0
      : initial.onboarding_status === "active"
        ? 5
        : initial.onboarding_status === "pending_review"
          ? 4
          : !saved?.contact_hours
            ? 1
            : !saved.service_areas
              ? 2
              : 3,
  );
  const [name, setName] = useState(initial?.name ?? "");
  const [owner, setOwner] = useState("");
  const [brands, setBrands] = useState("");
  const [opening, open] = useState("09:00");
  const [closing, close] = useState("18:00");
  const [working, setWorking] = useState(days.slice(0, 6));
  const [area, setArea] = useState<LocationValue>({
    tehsil_id: null,
    village_id: null,
  });
  const [areas, setAreas] = useState<LocationValue[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [started, setStarted] = useState(!!initial);
  const [hasAreas, setHasAreas] = useState(!!saved?.service_areas);
  const selected = Array.from(
    new Set(
      brands
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
    ),
  );
  const valid = [
    name.trim() &&
      owner.trim() &&
      selected.length &&
      selected.every((b) => b.length <= 100),
    working.length && opening && closing && opening < closing,
    areas.length || area.tehsil_id || hasAreas,
    true,
  ];
  const title = steps[step];
  async function submit() {
    if (busy || !valid[step]) return;
    setBusy(true);
    setError("");
    try {
      if (step === 0) {
        await apiJson.post("/v1/onboarding/start", {
          name: name.trim(),
          owner_name: owner.trim(),
          brands: selected,
          default_language: locale,
        });
        setStarted(true);
      } else if (step === 1) {
        await apiJson.put("/v1/onboarding/contact-hours", {
          business_hours: Object.fromEntries(
            days.map((d) => [
              d,
              working.includes(d) ? [opening, closing] : null,
            ]),
          ),
        });
      } else if (step === 2) {
        const list =
          area.tehsil_id && !areas.some((x) => x.tehsil_id === area.tehsil_id)
            ? [...areas, area]
            : areas;
        if (list.length) {
          await apiJson.put("/v1/onboarding/service-areas", {
            tehsil_codes: list.map((x) => x.tehsil_id),
          });
          setAreas(list);
          setHasAreas(true);
        }
      } else await apiJson.post("/v1/onboarding/submit", {});
      go(step + 1);
    } catch (e) {
      if (
        e instanceof ApiError &&
        ["already_onboarded", "already_submitted"].includes(e.code)
      ) {
        location.reload();
        return;
      }
      setError(t("retry"));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <form
        className="space-y-5"
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        {step < 4 && (
          <>
            <p className="text-body-medium text-text-secondary">
              {t("step", { at: step + 1, total: 4 })}
            </p>
            <progress
              aria-label={t(title)}
              max={4}
              value={step + 1}
              className="h-2 w-full accent-accent-600"
            />
          </>
        )}
        <Heading title={t(title)} hint={t(title + "Hint")} />
        {step === 0 && (
          <>
            <Field
              label={t("owner")}
              autoComplete="name"
              maxLength={200}
              value={owner}
              onChange={(e) => setOwner(e.target.value)}
              data-testid="owner"
            />
            <Field
              label={t("business")}
              autoComplete="organization"
              maxLength={200}
              value={name}
              onChange={(e) => setName(e.target.value)}
              data-testid="business"
            />
            <Field
              label={t("brands")}
              value={brands}
              maxLength={500}
              onChange={(e) => setBrands(e.target.value)}
              data-testid="brands"
            />
          </>
        )}
        {step === 1 && (
          <>
            <div className="flex flex-wrap gap-2">
              {days.map((d, i) => (
                <Button
                  key={d}
                  className="min-h-12 rounded-xl"
                  variant={working.includes(d) ? "ghost" : "secondary"}
                  aria-pressed={working.includes(d)}
                  onClick={() =>
                    setWorking(
                      working.includes(d)
                        ? working.filter((x) => x !== d)
                        : [...working, d],
                    )
                  }
                >
                  {new Intl.DateTimeFormat(locale, {
                    weekday: "short",
                    timeZone: "UTC",
                  }).format(Date.UTC(2024, 0, 1 + i))}
                </Button>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Field
                label={t("opens")}
                type="time"
                value={opening}
                onChange={(e) => open(e.target.value)}
              />
              <Field
                label={t("closes")}
                type="time"
                value={closing}
                onChange={(e) => close(e.target.value)}
              />
            </div>
            {!valid[1] && <Problem message={t("timeError")} />}
          </>
        )}
        {step === 2 && (
          <>
            {areas.length === 0 && hasAreas && <p>{t("saved")}</p>}
            {areas.map((x) => (
              <Button
                key={x.tehsil_id}
                className="me-2 min-h-12"
                variant="ghost"
                trailingIcon={RiCloseLine}
                onClick={() => setAreas(areas.filter((a) => a !== x))}
              >
                {x.tehsil}
              </Button>
            ))}
            <LocationPicker
              key={areas.length}
              lang={locale}
              service
              onChange={setArea}
            />
            <Button
              variant="secondary"
              className="min-h-12"
              disabled={
                !area.tehsil_id ||
                areas.some((x) => x.tehsil_id === area.tehsil_id)
              }
              onClick={() => {
                setAreas([...areas, area]);
                setArea({ tehsil_id: null, village_id: null });
              }}
            >
              {t("another")}
            </Button>
          </>
        )}
        {step >= 3 && (
          <div className="space-y-3 rounded-3xl border border-border-button-default bg-background-secondary-default p-5">
            <p className="break-words text-title-2-medium">{name}</p>
            {brands && (
              <p className="break-words text-headline-regular">{brands}</p>
            )}
            <p className="flex gap-2">
              <RiCheckLine aria-hidden />
              {t("hours")}
              {!initial && " · " + opening + " – " + closing}
            </p>
            <p className="flex flex-wrap gap-2">
              <RiCheckLine aria-hidden />
              {t("areas")} {areas.map((x) => x.tehsil).join(", ")}
            </p>
          </div>
        )}
        {step === 3 && saved?.rejection_reason && (
          <Problem message={saved.rejection_reason} />
        )}
        <Problem message={error} />
        {step < 4 && (
          <Next data-testid="dealer-next" disabled={busy || !valid[step]}>
            {busy
              ? t("loading")
              : t(step === 3 ? "submit" : step === 0 ? "saveShop" : "next")}
          </Next>
        )}
        {step === 4 && (
          <Button
            variant="secondary"
            className="min-h-12 w-full"
            onClick={() => location.reload()}
          >
            {t("refresh")}
          </Button>
        )}
        {step < 4 && (!started || step > 1) && (
          <Button
            disabled={busy}
            variant="secondary"
            className="min-h-12 w-full"
            onClick={() => {
              setError("");
              if (!started) back();
              else go(step - 1);
            }}
          >
            {t("back")}
          </Button>
        )}
      </form>
      {step === 4 && <Team />}
    </>
  );
}

function Team() {
  const s = useTranslations("settings");
  const t = useTranslations("access");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [role, select] = useState("sales");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [added, setAdded] = useState(false);
  async function invite() {
    if (busy) return;
    setBusy(true);
    setError("");
    setAdded(false);
    try {
      await apiJson.post("/v1/onboarding/invite-staff", [
        { name: name.trim(), phone, role },
      ]);
      setName("");
      setPhone("");
      setAdded(true);
    } catch (e) {
      setError(
        t(e instanceof ApiError && e.status === 409 ? "unavailable" : "retry"),
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="rounded-3xl border border-border-button-default p-4">
      <summary className="cursor-pointer py-3 text-headline-medium">
        {s("addPerson")}
      </summary>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          void invite();
        }}
      >
        <p className="text-body-regular text-text-secondary">
          {t("inviteHint")}
        </p>
        <Field
          label={s("name")}
          value={name}
          maxLength={200}
          onChange={(e) => {
            setAdded(false);
            setName(e.target.value);
          }}
        />
        <Field
          label={s("phone")}
          value={phone}
          inputMode="tel"
          maxLength={10}
          onChange={(e) => setPhone(e.target.value.replace(/\D/g, ""))}
        />
        <div
          className="flex flex-wrap gap-2"
          role="group"
          aria-label={s("roleLabel")}
        >
          {(["sales", "service", "recovery"] as const).map((r) => (
            <Button
              key={r}
              variant={role === r ? "ghost" : "secondary"}
              aria-pressed={role === r}
              onClick={() => select(r)}
              className="min-h-12"
            >
              {s("role." + r)}
            </Button>
          ))}
        </div>
        <Next disabled={busy || !name.trim() || phone.length !== 10}>
          {s("add")}
        </Next>
        {added && <p role="status">{t("added")}</p>}
        <Problem message={error} />
      </form>
    </details>
  );
}
