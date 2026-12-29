"use client";

import { useCallback, useEffect, useState } from "react";
import { Card } from "@/components/ui/card";
import { PageHead, ReasonAction, Segmented, when } from "@/components/admin-kit";
import { apiJson } from "@/lib/api";

interface Dispute {
  id: string;
  state: string;
  listing_title: string;
  kind: string;
  owner_name: string;
  renter_name: string;
  start_date: string;
  end_date: string;
  dispute_reason: string | null;
  resolution: string | null;
  updated_at: string;
  events: { action: string; by: string; to_state: string; note: string | null; at: string }[];
}

export default function DisputesPage() {
  const [state, setState] = useState<"disputed" | "resolved">("disputed");
  const [rows, setRows] = useState<Dispute[] | null>(null);

  const load = useCallback(() => {
    apiJson.get<Dispute[]>(`/v1/admin/rentals/bookings?state=${state}`).then(setRows);
  }, [state]);
  useEffect(load, [load]);

  return (
    <>
      <PageHead title="Rental disputes" count={rows?.length}>
        <Segmented value={state} onChange={setState}
          options={[{ value: "disputed", label: "Open" }, { value: "resolved", label: "Resolved" }]} />
      </PageHead>
      {rows?.length === 0 && <Card><p className="text-sm text-muted">No disputes.</p></Card>}
      <div className="grid items-start gap-3 md:grid-cols-2" data-testid="dispute-list">
        {rows?.map((d) => (
          <Card key={d.id} className="space-y-2">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <p className="font-medium">{d.listing_title} <span className="text-xs text-muted">({d.kind})</span></p>
              <p className="text-xs text-muted">{d.start_date} → {d.end_date}</p>
            </div>
            <p className="text-sm">Owner <b>{d.owner_name}</b> · Renter <b>{d.renter_name}</b></p>
            <p className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">{d.dispute_reason ?? "No reason given"}</p>
            {d.resolution && <p className="rounded-lg bg-primary/10 px-3 py-2 text-sm">Resolution: {d.resolution}</p>}
            <details className="text-xs">
              <summary className="cursor-pointer text-muted">History ({d.events.length})</summary>
              <ul className="mt-1 space-y-0.5">
                {d.events.map((e, i) => (
                  <li key={i}>{when(e.at)} · {e.by} · {e.action} → {e.to_state}{e.note ? ` — ${e.note}` : ""}</li>
                ))}
              </ul>
            </details>
            {d.state === "disputed" && (
              <ReasonAction
                label="Resolve"
                placeholder="Resolution (both parties' trust badges are recomputed)"
                onSubmit={async (note) => {
                  await apiJson.post(`/v1/admin/rentals/bookings/${d.id}/resolve`, { resolution: note });
                  load();
                }}
              />
            )}
          </Card>
        ))}
      </div>
    </>
  );
}
