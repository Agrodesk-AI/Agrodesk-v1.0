"use client";

import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { PageHead, ReasonAction, Segmented, when } from "@/components/admin-kit";
import { apiJson } from "@/lib/api";

interface Item {
  id: string;
  target_type: "post" | "reply";
  target_id: string;
  source: string;
  reasons: string[];
  status: "open" | "closed";
  sla_due_at: string;
  overdue: boolean;
  body: string | null;
  author_name: string | null;
  report_count: number;
  decision: string | null;
  created_at: string;
}

export default function ModerationPage() {
  const [status, setStatus] = useState<"open" | "closed">("open");
  const [items, setItems] = useState<Item[] | null>(null);

  const load = useCallback(() => {
    apiJson.get<Item[]>(`/v1/admin/moderation?status=${status}`).then(setItems);
  }, [status]);
  useEffect(load, [load]);

  const decide = (id: string, decision: "approve" | "remove") => async (note: string) => {
    await apiJson.post(`/v1/admin/moderation/${id}/decide`, { decision, note: note || null });
    load();
  };

  return (
    <>
      <PageHead title="Moderation queue" count={items?.length}>
        <Segmented value={status} onChange={setStatus}
          options={[{ value: "open", label: "Open" }, { value: "closed", label: "Decided" }]} />
      </PageHead>
      {items?.length === 0 && <Card><p className="text-sm text-muted">Nothing waiting. 🎉</p></Card>}
      <div className="grid items-start gap-3 md:grid-cols-2" data-testid="mod-queue">
        {items?.map((it) => (
          <Card key={it.id} className="space-y-2">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Badge>{it.target_type}</Badge>
              <Badge tone={it.source === "reports" ? "hot" : "default"}>{it.source}</Badge>
              {it.reasons.map((r) => <Badge key={r} tone="danger">{r}</Badge>)}
              {it.report_count > 0 && <span className="text-muted">{it.report_count} report(s)</span>}
              <span className={it.overdue ? "font-medium text-danger" : "text-muted"}>
                {it.status === "open" ? `SLA ${when(it.sla_due_at)}${it.overdue ? " · overdue" : ""}` : `decided: ${it.decision}`}
              </span>
            </div>
            <p className="text-xs text-muted">{it.author_name ?? "unknown"} · {when(it.created_at)}</p>
            <p className="whitespace-pre-wrap text-sm">{it.body ?? <em className="text-muted">content deleted</em>}</p>
            {it.status === "open" && (
              <div className="flex flex-wrap gap-2">
                <ReasonAction label="Approve" placeholder="Note (optional)" required={false} onSubmit={decide(it.id, "approve")} />
                <ReasonAction label="Remove" variant="danger" placeholder="Why remove? (shown in audit)" onSubmit={decide(it.id, "remove")} />
              </div>
            )}
          </Card>
        ))}
      </div>
    </>
  );
}
