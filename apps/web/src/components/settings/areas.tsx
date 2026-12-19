"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { Home, MapPin, X } from "lucide-react";
import { apiJson } from "@/lib/api";
import { errText } from "@/lib/errors";
import { useLocaleCtx } from "@/lib/i18n/provider";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { Place, ServiceArea } from "@/lib/types";

const selectCls =
  "h-11 w-full rounded-xl border border-border bg-surface px-3 text-sm outline-none focus:border-primary disabled:opacity-50";

function usePlaces(path: string | null): Place[] {
  const [rows, setRows] = useState<Place[]>([]);
  useEffect(() => {
    if (!path) return setRows([]);
    let live = true;
    apiJson.get<Place[]>(path).then((v) => live && setRows(v)).catch(() => live && setRows([]));
    return () => {
      live = false;
    };
  }, [path]);
  return rows;
}

/** Tehsils this dealer covers. Agrodesk Guide leads are routed by these
 *  (home tehsil first, then the others, then same-district fallback). */
export function AreasSection() {
  const t = useTranslations("settings");
  const [areas, setAreas] = useState<ServiceArea[] | null>(null);
  const [stateId, setStateId] = useState<number | null>(null);
  const [districtId, setDistrictId] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const { locale } = useLocaleCtx();
  const states = usePlaces(`/v1/locations/states?lang=${locale}`);
  const districts = usePlaces(stateId ? `/v1/locations/states/${stateId}/districts?lang=${locale}` : null);
  const tehsils = usePlaces(districtId ? `/v1/locations/districts/${districtId}/tehsils?lang=${locale}` : null);

  const [loadFailed, setLoadFailed] = useState(false);
  const load = useCallback(() => {
    setLoadFailed(false);
    void apiJson.get<ServiceArea[]>(`/v1/dealer/service-areas?lang=${locale}`)
      .then(setAreas).catch(() => setLoadFailed(true));
  }, [locale]);
  useEffect(load, [load]);
  if (loadFailed) return <ErrorState onRetry={load} />;
  if (!areas) return <LoadingSkeleton />;

  const change = (next: ServiceArea[]) => {
    // keep exactly one home: the first area becomes home if the home was removed
    if (next.length && !next.some((a) => a.is_home)) next = next.map((a, i) => ({ ...a, is_home: i === 0 }));
    setAreas(next);
    setDirty(true);
    setMsg(null);
  };
  const toggle = (p: Place) =>
    areas.some((a) => a.tehsil_id === p.id)
      ? change(areas.filter((a) => a.tehsil_id !== p.id))
      : change([...areas, { tehsil_id: p.id, name: p.name, name_en: p.name_en, is_home: areas.length === 0 }]);

  async function save() {
    if (!areas) return;
    setSaving(true);
    try {
      setAreas(
        await apiJson.put<ServiceArea[]>(`/v1/dealer/service-areas?lang=${locale}`, {
          areas: areas.map(({ tehsil_id, is_home }) => ({ tehsil_id, is_home })),
        }),
      );
      setDirty(false);
      setMsg({ ok: true, text: t("saved") });
    } catch (e) {
      setMsg({ ok: false, text: errText(t, e) });
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="space-y-3" data-testid="areas">
      <Card className="space-y-3">
        <div>
          <h2 className="flex items-center gap-2 font-medium"><MapPin className="h-4 w-4" /> {t("areas")}</h2>
          <p className="text-xs text-muted">{t("areasNote")}</p>
        </div>

        {areas.length === 0 ? (
          <p className="rounded-xl bg-subtle p-2 text-sm">{t("noAreas")}</p>
        ) : (
          <ul className="divide-y divide-border" data-testid="area-list">
            {areas.map((a) => (
              <li key={a.tehsil_id} className="flex items-center justify-between gap-2 py-2 text-sm">
                <span className="flex items-center gap-2">
                  {a.is_home && <Home className="h-4 w-4 text-primary" aria-label={t("home")} />}
                  {a.name}
                </span>
                <span className="flex items-center gap-1">
                  {!a.is_home && (
                    <Button variant="ghost" size="sm"
                      onClick={() => change(areas.map((x) => ({ ...x, is_home: x.tehsil_id === a.tehsil_id })))}>
                      {t("makeHome")}
                    </Button>
                  )}
                  <Button variant="ghost" size="sm" aria-label={t("remove")}
                    onClick={() => change(areas.filter((x) => x.tehsil_id !== a.tehsil_id))}>
                    <X className="h-4 w-4" />
                  </Button>
                </span>
              </li>
            ))}
          </ul>
        )}

        <div className="grid gap-2 sm:grid-cols-2">
          <select className={selectCls} value={stateId ?? ""} aria-label={t("state")}
            onChange={(e) => { setStateId(Number(e.target.value) || null); setDistrictId(null); }}>
            <option value="">{t("state")}</option>
            {states.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
          <select className={selectCls} value={districtId ?? ""} disabled={!stateId} aria-label={t("district")}
            data-testid="district-select"
            onChange={(e) => setDistrictId(Number(e.target.value) || null)}>
            <option value="">{t("district")}</option>
            {districts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </div>
        {tehsils.length > 0 && (
          <div className="flex flex-wrap gap-2" data-testid="tehsil-options">
            {tehsils.map((p) => {
              const on = areas.some((a) => a.tehsil_id === p.id);
              return (
                <button key={p.id} type="button" onClick={() => toggle(p)}
                  className={`rounded-full border px-3 py-1 text-xs ${on ? "border-primary bg-primary/10 text-primary" : "border-border text-muted"}`}>
                  {on ? "✓ " : "+ "}{p.name}
                </button>
              );
            })}
          </div>
        )}

        {msg && <p className={`text-sm ${msg.ok ? "text-primary" : "text-danger"}`}>{msg.text}</p>}
        <Button className="w-full" onClick={save} disabled={saving || !dirty} data-testid="save-areas">
          {t("save")}
        </Button>
      </Card>
    </section>
  );
}
