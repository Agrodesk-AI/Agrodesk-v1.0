"use client";

import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PageHead, ReasonAction, Segmented, when } from "@/components/admin-kit";
import { ApiError, apiJson } from "@/lib/api";

interface Flag {
  id: string;
  kind: string;
  farmer_ids: string[];
  detail: Record<string, unknown>;
  status: "open" | "closed";
  note: string | null;
  created_at: string;
}

const BADGES = ["trusted_renter", "helpful_neighbour"] as const;

export default function TrustAdminPage() {
  const [status, setStatus] = useState<"open" | "closed">("open");
  const [flags, setFlags] = useState<Flag[] | null>(null);
  const [recompute, setRecompute] = useState<string | null>(null);

  const load = useCallback(() => {
    apiJson.get<Flag[]>(`/v1/admin/trust/flags?status=${status}`).then(setFlags);
  }, [status]);
  useEffect(load, [load]);

  return (
    <>
      <PageHead title="Trust" count={flags?.length}>
        <div className="flex items-center gap-2">
          <Segmented value={status} onChange={setStatus}
            options={[{ value: "open", label: "Open flags" }, { value: "closed", label: "Closed" }]} />
          <Button size="sm" variant="outline" onClick={async () => {
            const r = await apiJson.post<Record<string, number>>("/v1/admin/trust/recompute", {});
            setRecompute(`farmers ${r.farmers} · +${r.awarded} / −${r.revoked} badges · ${r.ring_flags} new flags`);
            load();
          }}>Recompute now</Button>
        </div>
      </PageHead>
      {recompute && <p className="mb-3 text-xs text-muted">Last run: {recompute}</p>}

      <p className="mb-2 text-xs text-muted">
        Flags never penalise automatically. Review the pair, then close with a note or revoke a badge below.
      </p>
      {flags?.length === 0 && <Card><p className="text-sm text-muted">No flags.</p></Card>}
      <div className="grid items-start gap-3 md:grid-cols-2" data-testid="flag-list">
        {flags?.map((f) => (
          <Card key={f.id} className="space-y-2">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Badge tone="hot">{f.kind}</Badge>
              <span className="text-muted">{when(f.created_at)}</span>
              {Object.entries(f.detail).map(([k, v]) => <span key={k}>{k}: <b>{String(v)}</b></span>)}
            </div>
            <div className="space-y-0.5 font-mono text-xs">
              {f.farmer_ids.map((id) => <p key={id}>{id}</p>)}
            </div>
            {f.note && <p className="text-sm">Note: {f.note}</p>}
            {f.status === "open" && (
              <ReasonAction label="Close flag" variant="outline" placeholder="Finding (e.g. relatives, legit)"
                onSubmit={async (note) => {
                  await apiJson.post(`/v1/admin/trust/flags/${f.id}/close`, { note });
                  load();
                }} />
            )}
          </Card>
        ))}
      </div>

      <RevokeBadge />
    </>
  );
}

function RevokeBadge() {
  const [farmerId, setFarmerId] = useState("");
  const [badge, setBadge] = useState<(typeof BADGES)[number]>("trusted_renter");
  const [reason, setReason] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  async function submit() {
    setMsg(null);
    try {
      await apiJson.post(`/v1/admin/trust/farmers/${farmerId.trim()}/badges/${badge}/revoke`, { reason: reason.trim() });
      setMsg("Revoked. The system won't re-award it for 90 days.");
      setReason("");
    } catch (e) {
      setMsg(e instanceof ApiError && e.code === "no_live_badge" ? "That farmer has no live badge of this kind." : "Failed.");
    }
  }

  return (
    <Card className="mt-6 space-y-2">
      <p className="font-medium">Revoke a badge</p>
      <Input placeholder="Farmer id (uuid)" value={farmerId} onChange={(e) => setFarmerId(e.target.value)} className="h-10 font-mono text-sm" />
      <div className="flex flex-wrap gap-2">
        <select value={badge} onChange={(e) => setBadge(e.target.value as (typeof BADGES)[number])}
          className="h-10 rounded-xl border border-border bg-surface px-3 text-sm">
          {BADGES.map((b) => <option key={b} value={b}>{b}</option>)}
        </select>
        <Input placeholder="Reason (audit)" value={reason} onChange={(e) => setReason(e.target.value)} className="h-10 flex-1" />
        <Button variant="danger" disabled={!/^[0-9a-f-]{36}$/i.test(farmerId.trim()) || reason.trim().length < 3} onClick={submit}>
          Revoke
        </Button>
      </div>
      {msg && <p className="text-xs text-muted">{msg}</p>}
    </Card>
  );
}
