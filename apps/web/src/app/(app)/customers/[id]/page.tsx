"use client";

import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { ArrowLeft, Briefcase, IndianRupee, Phone, Tractor, User } from "lucide-react";
import { apiJson } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { fmtDateTime, fmtPhone } from "@/lib/dates";
import { fmtInr } from "@/lib/money";
import { cn } from "@/lib/utils";
import type { ActivityItem, Customer } from "@/lib/types";

/* Icon and colour per activity kind. */
const KIND_META: Record<string, { Icon: typeof User; color: string }> = {
  lead: { Icon: User, color: "text-primary" },
  job: { Icon: Briefcase, color: "text-warning" },
  due: { Icon: IndianRupee, color: "text-danger" },
  stock: { Icon: Tractor, color: "text-success" },
};

/* Link to the entity detail page. */
function entityHref(item: ActivityItem): string {
  switch (item.kind) {
    case "lead":
      return `/leads/${item.entity_id}`;
    case "job":
      return `/service/${item.entity_id}`;
    case "due":
      return `/dues/${item.entity_id}`;
    case "stock":
      return `/stock/${item.entity_id}`;
  }
}

export default function CustomerDetailPage() {
  const t = useTranslations("customerDetail");
  const { id } = useParams<{ id: string }>();
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [activity, setActivity] = useState<ActivityItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadFailed(false);
    try {
      const [c, a] = await Promise.all([
        apiJson.get<Customer>(`/v1/customers/${id}`),
        apiJson.get<ActivityItem[]>(`/v1/customers/${id}/activity`),
      ]);
      setCustomer(c);
      setActivity(a);
    } catch {
      setLoadFailed(true);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  if (loadFailed) return <ErrorState onRetry={load} />;
  if (loading && !customer) return <LoadingSkeleton />;
  if (!customer) return <ErrorState message={t("notFound")} />;

  return (
    <div className="space-y-4 pb-4">
      <header className="flex items-center gap-3">
        <Link href="/leads" className="text-muted hover:text-foreground">
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <div>
          <h1 className="text-xl font-semibold">{customer.name}</h1>
          <p className="text-sm text-muted">{fmtPhone(customer.phone)}</p>
        </div>
      </header>

      {/* Customer info card */}
      <Card className="space-y-2">
        <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
          {customer.village && (
            <span>
              <span className="text-muted">{t("village")}: </span>{customer.village}
            </span>
          )}
          {customer.crop && (
            <span>
              <span className="text-muted">{t("crop")}: </span>{customer.crop}
            </span>
          )}
          {customer.farm_size_acres && (
            <span>
              <span className="text-muted">{t("farmSize")}: </span>
              {customer.farm_size_acres} {t("acres")}
            </span>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          {customer.consent_whatsapp && <Badge>{t("whatsapp")}</Badge>}
          {customer.consent_call && <Badge>{t("call")}</Badge>}
          {customer.opted_out_at && <Badge tone="danger">{t("optedOut")}</Badge>}
        </div>
        {customer.notes && <p className="text-sm text-muted">{customer.notes}</p>}
        <a href={`tel:${customer.phone}`} className="inline-flex items-center gap-1.5 text-sm text-primary">
          <Phone className="h-3.5 w-3.5" /> {t("callCustomer")}
        </a>
      </Card>

      {/* Activity timeline */}
      <section className="space-y-2">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
          {t("activityTitle")}
        </h2>
        {activity.length === 0 ? (
          <p className="text-sm text-muted">{t("noActivity")}</p>
        ) : (
          <ul className="space-y-2">
            {activity.map((item) => {
              const meta = KIND_META[item.kind] ?? KIND_META.lead;
              return (
                <li key={`${item.kind}-${item.entity_id}`}>
                  <Link href={entityHref(item)}>
                    <Card className="flex items-start gap-3 p-3 hover:border-primary">
                      <meta.Icon className={cn("mt-0.5 h-4 w-4 shrink-0", meta.color)} />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-2">
                          <span className="truncate font-medium text-sm">{item.title}</span>
                          {item.status && (
                            <Badge className="shrink-0 text-xs">{item.status}</Badge>
                          )}
                        </div>
                        {item.subtitle && (
                          <p className="truncate text-xs text-muted">{item.subtitle}</p>
                        )}
                        <div className="mt-1 flex items-center gap-3 text-xs text-muted">
                          <span>{t(item.kind)}</span>
                          {item.amount && <span>{fmtInr(item.amount)}</span>}
                          <span className="ml-auto">{fmtDateTime(item.at)}</span>
                        </div>
                      </div>
                    </Card>
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
