"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { ErrorState, LoadingSkeleton } from "@/components/ui/screen-state";
import { EmptyState } from "@/components/ui/empty";
import { LogOut, Phone, Plus, UserMinus, UserPlus } from "lucide-react";
import { apiJson } from "@/lib/api";
import { authStore, decodePrincipal } from "@/lib/auth";
import { errText } from "@/lib/errors";
import { fmtPhone } from "@/lib/dates";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip } from "@/components/ui/chip";
import { Input } from "@/components/ui/input";
import { Sheet } from "@/components/ui/sheet";
import type { StaffMember, StaffRole } from "@/lib/types";

const ROLES: StaffRole[] = ["sales", "service", "recovery", "owner"];

function workload(s: StaffMember): number {
  return s.open_leads + s.pending_tasks + s.open_dues + s.active_jobs;
}

function InviteSheet({ onDone, onClose }: { onDone(): void; onClose(): void }) {
  const t = useTranslations("settings");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState<StaffRole>("sales");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await apiJson.post("/v1/users", { name, phone, role });
      onDone();
    } catch (e) {
      setError(errText(t, e));
      setBusy(false);
    }
  }

  return (
    <Sheet open onOpenChange={(o) => !o && onClose()} title={t("addPerson")}>
      <div className="space-y-3">
        <Input placeholder={t("name")} value={name} autoFocus
          onChange={(e) => setName(e.target.value)} data-testid="staff-name" />
        <Input inputMode="numeric" placeholder={t("phone")} value={phone}
          onChange={(e) => setPhone(e.target.value)} data-testid="staff-phone" />
        <div className="flex flex-wrap gap-2">
          {ROLES.map((r) => (
            <Chip key={r} active={role === r} onClick={() => setRole(r)}>{t(`role.${r}`)}</Chip>
          ))}
        </div>
        <p className="text-xs text-muted">{t(`roleHint.${role}`)}</p>
        <p className="text-xs text-muted">{t("inviteNote")}</p>
        {error && <p className="text-sm text-danger">{error}</p>}
        <Button className="w-full" size="lg" data-testid="staff-submit"
          disabled={busy || !name.trim() || phone.replace(/\D/g, "").length < 10}
          onClick={submit}>
          {t("add")}
        </Button>
      </div>
    </Sheet>
  );
}

function EditSheet({
  person,
  staff,
  onDone,
  onClose,
}: {
  person: StaffMember;
  staff: StaffMember[];
  onDone(): void;
  onClose(): void;
}) {
  const t = useTranslations("settings");
  const me = decodePrincipal(authStore.access)?.user_id;
  const [role, setRole] = useState<StaffRole>(person.role);
  const targets = staff.filter((s) => s.active && s.id !== person.id);
  const [reassignTo, setReassignTo] = useState<string>(
    targets.find((s) => s.id === me)?.id ?? targets[0]?.id ?? "",
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const load = workload(person);

  async function patch(body: Record<string, unknown>) {
    setBusy(true);
    setError(null);
    try {
      await apiJson.patch(`/v1/users/${person.id}`, body);
      onDone();
    } catch (e) {
      setError(errText(t, e));
      setBusy(false);
    }
  }

  return (
    <Sheet open onOpenChange={(o) => !o && onClose()} title={person.name}>
      <div className="space-y-4">
        <div className="space-y-2">
          <p className="text-xs text-muted">{t("roleLabel")}</p>
          <div className="flex flex-wrap gap-2">
            {ROLES.map((r) => (
              <Chip key={r} active={role === r} onClick={() => setRole(r)}>{t(`role.${r}`)}</Chip>
            ))}
          </div>
          <Button variant="outline" className="w-full" disabled={busy || role === person.role}
            onClick={() => patch({ role })}>
            {t("saveRole")}
          </Button>
        </div>

        {person.active ? (
          <div className="space-y-2 border-t border-border pt-3">
            <p className="text-sm font-medium">{t("deactivate")}</p>
            <p className="text-xs text-muted">{t("deactivateNote")}</p>
            {load > 0 && (
              <label className="block space-y-1 text-sm">
                <span className="text-xs text-muted">
                  {t("reassign", {
                    leads: person.open_leads,
                    tasks: person.pending_tasks,
                    dues: person.open_dues,
                    jobs: person.active_jobs,
                  })}
                </span>
                <select
                  className="h-11 w-full rounded-xl border border-border bg-surface px-3"
                  value={reassignTo}
                  onChange={(e) => setReassignTo(e.target.value)}
                  data-testid="reassign-to"
                >
                  {targets.map((s) => (
                    <option key={s.id} value={s.id}>{s.name} · {t(`role.${s.role}`)}</option>
                  ))}
                </select>
              </label>
            )}
            <Button variant="danger" className="w-full" data-testid="deactivate"
              disabled={busy || person.id === me || (load > 0 && !reassignTo)}
              onClick={() => patch({ active: false, reassign_to: reassignTo || null })}>
              <UserMinus className="h-4 w-4" /> {t("deactivate")}
            </Button>
            {person.id === me && <p className="text-xs text-muted">{t("err.cannot_deactivate_self")}</p>}
          </div>
        ) : (
          <Button className="w-full" disabled={busy} onClick={() => patch({ active: true })}>
            <UserPlus className="h-4 w-4" /> {t("reactivate")}
          </Button>
        )}
        {person.active && person.id !== me && (
          <div className="space-y-1 border-t border-border pt-3">
            <Button variant="outline" className="w-full" disabled={busy} data-testid="sign-out-staff"
              onClick={async () => {
                setBusy(true);
                setError(null);
                try {
                  await apiJson.post(`/v1/users/${person.id}/sign-out`, {});
                  onDone();
                } catch (e) {
                  setError(errText(t, e));
                  setBusy(false);
                }
              }}>
              <LogOut className="h-4 w-4" /> {t("signOutStaff")}
            </Button>
            <p className="text-xs text-muted">{t("signOutStaffNote")}</p>
          </div>
        )}
        {error && <p className="text-sm text-danger">{error}</p>}
      </div>
    </Sheet>
  );
}

export function TeamSection() {
  const t = useTranslations("settings");
  const [staff, setStaff] = useState<StaffMember[] | null>(null);
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<StaffMember | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setStaff(await apiJson.get<StaffMember[]>("/v1/users"));
    } catch (e) {
      setError(errText(t, e, "loadFailed"));
    }
  }, [t]);
  useEffect(() => {
    load();
  }, [load]);

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!staff) return <LoadingSkeleton />;

  return (
    <section className="space-y-3" data-testid="team">
      <div className="flex items-center justify-between">
        <h2 className="font-medium">{t("team")}</h2>
        <Button size="sm" onClick={() => setAdding(true)} data-testid="add-person">
          <Plus className="h-4 w-4" /> {t("addPerson")}
        </Button>
      </div>
      {staff.length === 0 && <EmptyState title={t("noPeople")} />}
      <ul className="space-y-2">
        {staff.map((s) => (
          <li key={s.id}>
            <button type="button" className="w-full text-left" onClick={() => setEditing(s)}
              data-testid="staff-row">
              <Card className={`flex items-center justify-between gap-3 p-3 hover:border-primary ${s.active ? "" : "opacity-60"}`}>
                <div className="min-w-0">
                  <p className="flex items-center gap-2 font-medium">
                    {s.name}
                    <Badge tone={s.role === "owner" ? "primary" : "default"}>{t(`role.${s.role}`)}</Badge>
                    {!s.active && <Badge tone="dead">{t("inactive")}</Badge>}
                  </p>
                  <p className="flex items-center gap-1 text-xs text-muted">
                    <Phone className="h-3 w-3" /> {fmtPhone(s.phone)}
                  </p>
                </div>
                <p className="shrink-0 text-right text-xs text-muted">
                  {t("load", { leads: s.open_leads, tasks: s.pending_tasks })}
                  {(s.open_dues > 0 || s.active_jobs > 0) && (
                    <span className="block">{t("load2", { dues: s.open_dues, jobs: s.active_jobs })}</span>
                  )}
                </p>
              </Card>
            </button>
          </li>
        ))}
      </ul>
      {adding && <InviteSheet onClose={() => setAdding(false)} onDone={() => { setAdding(false); load(); }} />}
      {editing && (
        <EditSheet person={editing} staff={staff} onClose={() => setEditing(null)}
          onDone={() => { setEditing(null); load(); }} />
      )}
    </section>
  );
}
