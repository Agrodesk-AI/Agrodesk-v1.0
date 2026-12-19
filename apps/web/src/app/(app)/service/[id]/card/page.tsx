"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { ArrowLeft, Download, Printer } from "lucide-react";
import { apiJson, apiRaw } from "@/lib/api";
import { fmtDateTime, fmtPhone } from "@/lib/dates";
import { fmtDay, fmtInr } from "@/lib/money";
import { Button } from "@/components/ui/button";
import type { JobCard } from "@/lib/types";

/** Printable job card / workshop bill (A4 or 80 mm thermal via the browser print dialog). */
export default function JobCardPage() {
  const { id } = useParams<{ id: string }>();
  const t = useTranslations("jobCard");
  const st = useTranslations("service");
  const [card, setCard] = useState<JobCard | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    apiJson.get<JobCard>(`/v1/service/jobs/${id}/card`).then(setCard).catch(() => setFailed(true));
  }, [id]);

  if (failed) return <ErrorState message={st("loadFailed")} />;
  if (!card) return <LoadingSkeleton />;
  const j = card.job;
  const lines = j.lines ?? [];
  const tot = j.totals;
  const bill = tot?.total ?? j.final_amount ?? j.estimate_amount;
  const paid = j.amount_paid ? Number(j.amount_paid) : 0;
  const balance = j.final_amount ? Number(j.final_amount) - paid : null;

  return (
    <div className="pb-6">
      <div className="mb-4 flex items-center justify-between print:hidden">
        <Link href={`/service/${id}`} className="inline-flex items-center gap-1 text-sm text-muted">
          <ArrowLeft className="h-4 w-4" /> #{j.job_no}
        </Link>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" onClick={async () => {
            const res = await apiRaw(`${process.env.NEXT_PUBLIC_API_BASE || "/api/backend"}/v1/service/jobs/${id}/card.pdf`);
            if (!res.ok) return;
            const blob = await res.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `job-card-${j.job_no}.pdf`;
            a.click();
            URL.revokeObjectURL(url);
          }} data-testid="download-pdf">
            <Download className="h-4 w-4" /> {t("downloadPdf")}
          </Button>
          <Button size="sm" onClick={() => window.print()} data-testid="print-now">
            <Printer className="h-4 w-4" /> {t("print")}
          </Button>
        </div>
      </div>

      <article className="mx-auto max-w-2xl space-y-4 rounded-xl border border-border bg-card p-5 text-sm text-foreground print:max-w-none print:rounded-none print:border-0 print:p-0"
        data-testid="job-card">
        <header className="flex items-start justify-between gap-4 border-b border-border pb-3">
          <div>
            <h1 className="text-lg font-bold">{card.dealer_name}</h1>
            {card.dealer_city && <p>{card.dealer_city}</p>}
            {card.dealer_phone && <p>{fmtPhone(card.dealer_phone)}</p>}
          </div>
          <div className="text-right">
            <p className="text-base font-semibold">{t("cardTitle")}</p>
            <p>#{j.job_no} · {st(`type.${j.job_type}`)}</p>
            <p className="text-xs">{fmtDateTime(j.delivered_at ?? j.created_at)}</p>
          </div>
        </header>

        <section className="grid grid-cols-2 gap-3">
          <div>
            <p className="text-xs uppercase text-muted">{t("customer")}</p>
            <p className="font-medium">{j.customer_name}</p>
            <p>{fmtPhone(j.customer_phone)}</p>
          </div>
          <div>
            <p className="text-xs uppercase text-muted">{t("tractor")}</p>
            <p className="font-medium">{j.tractor_model}</p>
            <p>{[j.registration_no, j.hour_meter != null && `${j.hour_meter} h`].filter(Boolean).join(" · ")}</p>
          </div>
        </section>

        <section>
          <p className="text-xs uppercase text-muted">{st("complaint")}</p>
          <p>{j.complaint}</p>
          {j.work_done && (
            <>
              <p className="mt-2 text-xs uppercase text-muted">{st("workDone")}</p>
              <p>{j.work_done}</p>
            </>
          )}
        </section>

        {lines.length > 0 && (
          <div className="max-w-full overflow-x-auto">
            <table className="w-full border-collapse" data-testid="card-lines">
              <thead>
                <tr className="border-y border-border text-left text-xs uppercase text-muted">
                  <th className="py-1">{t("item")}</th>
                  <th className="py-1 text-right">{t("qty")}</th>
                  <th className="py-1 text-right">{t("unitPrice")}</th>
                  <th className="py-1 text-right">{t("amount")}</th>
                </tr>
              </thead>
              <tbody>
                {lines.map((ln) => (
                  <tr key={ln.id} className="border-b border-border align-top">
                    <td className="py-1">
                      {ln.description}
                      <span className="block text-xs text-muted">
                        {t(`kind.${ln.kind}`)}{ln.part_no ? ` · ${ln.part_no}` : ""}
                      </span>
                    </td>
                    <td className="py-1 text-right tabular-nums">{Number(ln.qty)}</td>
                    <td className="py-1 text-right tabular-nums">{fmtInr(ln.unit_price)}</td>
                    <td className="py-1 text-right tabular-nums">{fmtInr(ln.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <section className="ml-auto w-full max-w-xs space-y-1">
          {tot && (
            <>
              <p className="flex justify-between"><span>{t("subtotal")}</span><span className="tabular-nums">{fmtInr(tot.subtotal)}</span></p>
              {Number(tot.discount) > 0 && (
                <p className="flex justify-between"><span>{t("discount")}</span><span className="tabular-nums">− {fmtInr(tot.discount)}</span></p>
              )}
            </>
          )}
          <p className="flex justify-between border-t border-border pt-1 text-base font-bold">
            <span>{j.final_amount ? t("total") : t("estimateTotal")}</span><span className="tabular-nums">{fmtInr(bill)}</span>
          </p>
          {j.final_amount && (
            <>
              <p className="flex justify-between"><span>{t("paid")}</span><span className="tabular-nums">{fmtInr(paid)}</span></p>
              {balance !== null && balance > 0 && (
                <p className="flex justify-between font-semibold"><span>{t("balance")}</span><span className="tabular-nums">{fmtInr(balance)}</span></p>
              )}
            </>
          )}
        </section>

        {j.next_service_due_on && (
          <p className="rounded bg-subtle p-2 print:bg-transparent print:p-0">
            {t("nextServiceLine", {
              date: fmtDay(j.next_service_due_on),
              hours: j.next_service_due_hours ? ` / ${j.next_service_due_hours} h` : "",
            })}
          </p>
        )}

        <footer className="grid grid-cols-2 gap-6 pt-8 text-xs text-muted">
          <p className="border-t border-border pt-1">{t("customerSign")}</p>
          <p className="border-t border-border pt-1 text-right">{t("workshopSign")}</p>
        </footer>
        <p className="text-center text-[10px] text-muted">{t("notTaxInvoice")}</p>
      </article>
    </div>
  );
}
