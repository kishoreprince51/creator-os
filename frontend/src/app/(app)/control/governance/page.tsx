"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, Stat, StatusChip, timeAgo } from "@/components/ui";
import { IconShield, IconTrend } from "@/components/icons";

export default function GovernancePage() {
  const [moderation, setModeration] = useState<any>(null);
  const [safety, setSafety] = useState<any>(null);
  const [compliance, setCompliance] = useState<any>(null);
  const [audit, setAudit] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setErr("");
    try {
      const [m, s, c, a] = await Promise.all([
        api.moderation.dashboard(), api.safety.dashboard(), api.compliance.dashboard(),
        api.audit.list({ page_size: 15 }),
      ]);
      setModeration(m); setSafety(s); setCompliance(c); setAudit(a?.items || []);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  if (loading) return <Loading label="Loading governance" />;

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Governance" subtitle="Moderation, safety and audit. Blocked content cannot proceed.">
        <button className="btn btn-sm" type="button" onClick={() => void load()}>Refresh</button>
      </PageHeader>

      {err && <ErrorNote message={err} onRetry={() => void load()} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Moderation runs" value={moderation?.total_runs ?? 0} hint={`${moderation?.passed ?? 0} passed`} />
        <Stat label="Flagged" value={moderation?.flagged ?? 0} tone={moderation?.flagged ? "warn" : "default"} hint={`${moderation?.pending_reviews ?? 0} reviews open`} />
        <Stat label="Blocked" value={moderation?.blocked ?? 0} tone={moderation?.blocked ? "danger" : "default"} hint={`${moderation?.restricted_escalation ?? 0} escalated`} />
        <Stat label="Service failures" value={moderation?.service_failures ?? 0} hint="moderation provider errors" />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Content safety decisions" subtitle="Rule engine results by category" action={<Link className="btn btn-sm" href="/moderation">Open moderation</Link>} />
          <div className="grid grid-cols-2 gap-2 p-4 sm:grid-cols-3">
            {[["Passed", moderation?.passed, "var(--ok)"], ["With restrictions", moderation?.restricted, "var(--text)"],
              ["Flagged for review", moderation?.flagged, "var(--warn)"], ["Blocked", moderation?.blocked, "var(--danger)"],
              ["Restricted escalation", moderation?.restricted_escalation, "var(--danger)"], ["Insufficient evidence", moderation?.insufficient_evidence, "var(--warn)"]].map(([l, v, c]) => (
              <div key={String(l)} className="rounded-xl border px-3 py-2.5" style={{ borderColor: "var(--border)" }}>
                <div className="text-[10.5px] faint">{l}</div>
                <div className="mt-0.5 text-lg font-semibold" style={{ color: c as string }}>{v ?? 0}</div>
              </div>
            ))}
          </div>
        </Card>

        <Card>
          <CardHeader title="Safety" subtitle="Incidents and quarantine" action={<Link className="btn btn-sm" href="/safety">Open</Link>} />
          <div className="space-y-1.5 p-4">
            {safety && typeof safety === "object" ? (
              Object.entries(safety).filter(([, v]) => typeof v !== "object").slice(0, 8).map(([k, v]) => (
                <div key={k} className="flex items-center justify-between text-[12px]">
                  <span className="capitalize muted">{k.replaceAll("_", " ")}</span>
                  <span className="font-semibold">{String(v)}</span>
                </div>
              ))
            ) : <Empty title="No safety data" hint="The safety dashboard returned no values." />}
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Compliance" subtitle="Rights, consent and disclosure" action={<Link className="btn btn-sm" href="/compliance">Open</Link>} />
          <div className="space-y-1.5 p-4">
            {compliance && typeof compliance === "object" ? (
              Object.entries(compliance).filter(([, v]) => typeof v !== "object").slice(0, 8).map(([k, v]) => (
                <div key={k} className="flex items-center justify-between text-[12px]">
                  <span className="capitalize muted">{k.replaceAll("_", " ")}</span>
                  <span className="font-semibold">{String(v)}</span>
                </div>
              ))
            ) : <Empty title="No compliance data" />}
          </div>
        </Card>

        <Card>
          <CardHeader title="Audit events" subtitle="Latest sensitive actions" action={<Link className="btn btn-sm" href="/audit">Full log</Link>} />
          {audit.length === 0 ? <Empty title="No audit events" /> : (
            <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
              {audit.slice(0, 8).map((e) => (
                <li key={e.id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-[12px]">
                  <span className="truncate"><b>{e.action}</b> <span className="faint">by {e.actor_type}</span></span>
                  <span className="faint">{timeAgo(e.created_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card>
        <CardHeader title="Policy sources" subtitle="Platform rules must be verified before a publishing gate passes" />
        <div className="flex flex-wrap gap-2 p-4">
          <Link href="/moderation" className="chip"><IconShield className="h-3 w-3" /> Moderation policies</Link>
          <Link href="/compliance" className="chip"><IconTrend className="h-3 w-3" /> Compliance policies</Link>
          <Link href="/releases" className="chip">Release clearance</Link>
          <Link href="/authenticity" className="chip">Authenticity and provenance</Link>
        </div>
      </Card>
    </div>
  );
}
