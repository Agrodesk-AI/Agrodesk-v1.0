"use client";

import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PageHead, Segmented, when } from "@/components/admin-kit";
import { apiJson } from "@/lib/api";

interface Dealer {
  id: string;
  name: string;
  brands: string[];
  city: string | null;
  district: string | null;
  status: string;
  whatsapp_number: string | null;
  owner_name: string | null;
  owner_phone: string | null;
  verified_at: string | null;
  home_tehsil: string | null;
  service_tehsils: string[];
  routed_30d: number;
  created_at: string;
}

type Filter = "no" | "yes" | "all";

export default function DealersPage() {
  const [filter, setFilter] = useState<Filter>("no");
  const [rows, setRows] = useState<Dealer[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(() => {
    apiJson.get<Dealer[]>(`/v1/admin/dealers?verified=${filter}`).then(setRows);
  }, [filter]);
  useEffect(load, [load]);

  async function toggle(d: Dealer) {
    if (d.verified_at && !window.confirm(`Unverify ${d.name}? They stop receiving farmer leads.`)) return;
    setBusy(d.id);
    try {
      await apiJson.post(`/v1/admin/dealers/${d.id}/${d.verified_at ? "unverify" : "verify"}`, {});
      load();
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <PageHead title="Dealer verification" count={rows?.length}>
        <Segmented value={filter} onChange={setFilter} options={[
          { value: "no", label: "Pending" }, { value: "yes", label: "Verified" }, { value: "all", label: "All" },
        ]} />
      </PageHead>
      <p className="mb-3 text-xs text-muted">
        Only verified dealers receive farmer leads (design §5, trade-off 10). Check GST / brand authorisation before verifying.
      </p>
      {rows?.length === 0 && <Card><p className="text-sm text-muted">No dealers here.</p></Card>}
      <div className="grid items-start gap-3 md:grid-cols-2" data-testid="dealer-list">
        {rows?.map((d) => {
          const noArea = d.service_tehsils.length === 0;
          return (
            <Card key={d.id} className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0 space-y-1">
                <p className="font-medium">
                  {d.name} {d.verified_at ? <Badge tone="primary">verified</Badge> : <Badge tone="hot">pending</Badge>}
                  {d.status !== "active" && <Badge tone="dead">{d.status}</Badge>}
                </p>
                <p className="text-xs text-muted">
                  {d.brands.join(", ") || "no brands"} · {[d.city, d.district].filter(Boolean).join(", ") || "no city"}
                </p>
                <p className="text-xs text-muted">
                  Owner: {d.owner_name ?? "—"} {d.owner_phone ?? ""} · WhatsApp: {d.whatsapp_number ?? "—"}
                </p>
                <p className={`text-xs ${noArea ? "text-danger" : "text-muted"}`}>
                  {noArea ? "No service areas set — won't match any farmer" :
                    `Home: ${d.home_tehsil ?? "—"} · Serves: ${d.service_tehsils.join(", ")}`}
                </p>
                <p className="text-xs text-muted">
                  Leads routed (30d): {d.routed_30d} · joined {when(d.created_at)}
                  {d.verified_at && ` · verified ${when(d.verified_at)}`}
                </p>
              </div>
              <Button size="sm" variant={d.verified_at ? "outline" : "primary"} disabled={busy === d.id} onClick={() => toggle(d)}
                data-testid={`verify-${d.id}`}>
                {d.verified_at ? "Unverify" : "Verify"}
              </Button>
            </Card>
          );
        })}
      </div>
    </>
  );
}
