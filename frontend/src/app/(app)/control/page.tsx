"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, Stat, StatusChip, timeAgo } from "@/components/ui";
import {
  IconActivity, IconArrow, IconCalendar, IconCheck, IconControl, IconFlow, IconLink, IconShield,
  IconStudio, IconTrend, IconUsers,
} from "@/components/icons";

export default function ControlCentrePage() {
  const [accounts, setAccounts] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);
  const [publishing, setPublishing] = useState<any>(null);
  const [audit, setAudit] = useState<any[]>([]);
  const [moderation, setModeration] = useState<any>(null);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setErr("");
    try {
      const [a, ap, p, au, m] = await Promise.all([
        api.publishing.accounts(), api.approvals.list("PENDING"), api.publishing.dashboard(),
        api.audit.list({ page_size: 8 }), api.moderation.dashboard(),
      ]);
      setAccounts(a); setApprovals(ap?.items || []); setPublishing(p); setAudit(au?.items || []); setModeration(m);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  if (loading) return <Loading label="Loading control centre" />;

  const connected = accounts.filter((a) => a.connection_status === "CONNECTED").length;

  const destinations = [
    { href: "/control/accounts", title: "Social Accounts", desc: "Connect Instagram and YouTube. Manage multiple accounts and OAuth status.", icon: IconLink, meta: `${connected} connected` },
    { href: "/control/calendar", title: "Publishing calendar", desc: "Month view of scheduled, published, failed and draft posts.", icon: IconCalendar, meta: `${publishing?.scheduled ?? 0} scheduled` },
    { href: "/approvals", title: "Approvals", desc: "One decision point for publishing and sensitive actions.", icon: IconCheck, meta: `${approvals.length} pending` },
    { href: "/publishing", title: "Publishing jobs", desc: "Campaigns, per-platform jobs, retries and verification.", icon: IconFlow, meta: `${publishing?.jobs ?? 0} jobs` },
    { href: "/control/governance", title: "Governance", desc: "Moderation decisions, safety incidents and audit events.", icon: IconShield, meta: `${moderation?.flagged ?? 0} flagged` },
    { href: "/compliance", title: "Compliance", desc: "Rights, consent, disclosures and compliance reviews.", icon: IconControl, meta: "records" },
    { href: "/safety", title: "Safety", desc: "Assessments, incidents and quarantine actions.", icon: IconShield, meta: "live" },
    { href: "/analytics", title: "Analytics", desc: "Performance, experiments and recommendations.", icon: IconTrend, meta: "reports" },
    { href: "/audit", title: "Audit log", desc: "Every sensitive action with actor and outcome.", icon: IconActivity, meta: "full history" },
    { href: "/settings", title: "Settings", desc: "Workspace settings and all remaining modules.", icon: IconStudio, meta: "admin" },
  ];

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Control Centre" subtitle="Accounts, schedule, approvals and governance. Nothing is published without your authority." />

      {err && <ErrorNote message={err} onRetry={() => void load()} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Connected accounts" value={connected} tone={connected ? "ok" : "default"} hint={`${accounts.length} account record(s)`} />
        <Stat label="Published" value={publishing?.published ?? 0} tone="ok" hint="confirmed by platform result" />
        <Stat label="Pending approvals" value={approvals.length} tone={approvals.length ? "warn" : "default"} hint="publishing waits for you" />
        <Stat label="Blocked uploads" value={publishing?.blocked ?? 0} tone={publishing?.blocked ? "danger" : "default"} hint={`${publishing?.failed ?? 0} failed`} />
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {destinations.map((d) => {
          const Icon = d.icon;
          return (
            <Link key={d.href} href={d.href}
              className="card group flex flex-col gap-2 p-4 transition-all hover:-translate-y-0.5 hover:shadow-lg">
              <div className="flex items-start justify-between">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl" style={{ background: "var(--accent-soft)", color: "var(--accent)" }}>
                  <Icon className="h-4 w-4" />
                </span>
                <span className="chip">{d.meta}</span>
              </div>
              <div>
                <h3 className="text-[13px] font-semibold">{d.title}</h3>
                <p className="mt-0.5 text-[11.5px] muted">{d.desc}</p>
              </div>
              <span className="mt-auto inline-flex items-center gap-1 text-[11px] font-medium" style={{ color: "var(--accent)" }}>
                Open <IconArrow className="h-3 w-3 transition-transform group-hover:translate-x-0.5" />
              </span>
            </Link>
          );
        })}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Pending approvals" subtitle="Sensitive actions that wait for the Boss" action={<Link className="btn btn-sm" href="/approvals">Open</Link>} />
          {approvals.length === 0 ? <Empty title="Nothing to approve" hint="Requests appear here." /> : (
            <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
              {approvals.slice(0, 5).map((a: any) => (
                <li key={a.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
                  <div className="min-w-0">
                    <div className="truncate text-[12px] font-medium">{a.payload?.title || a.approval_type.replaceAll("_", " ")}</div>
                    <div className="text-[10.5px] faint">{timeAgo(a.created_at)}</div>
                  </div>
                  <StatusChip status="PENDING" />
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card>
          <CardHeader title="Recent audit events" subtitle="Actor and action are recorded" action={<Link className="btn btn-sm" href="/audit">Full log</Link>} />
          {audit.length === 0 ? <Empty title="No audit events" /> : (
            <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
              {audit.map((e) => (
                <li key={e.id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-[12px]">
                  <span className="truncate"><b>{e.action}</b> <span className="faint">by {e.actor_type}</span></span>
                  <span className="faint">{timeAgo(e.created_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}
