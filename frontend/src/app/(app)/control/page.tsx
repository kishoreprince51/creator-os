"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, Stat, StatusChip, timeAgo } from "@/components/ui";
import { IconCalendar, IconLink, IconShield } from "@/components/icons";

type Tab = "accounts" | "calendar" | "approvals" | "governance";

export default function ControlCentrePage() {
  const [tab, setTab] = useState<Tab>("accounts");
  const [accounts, setAccounts] = useState<any[]>([]);
  const [platforms, setPlatforms] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [calendar, setCalendar] = useState<any>({ items: [] });
  const [month, setMonth] = useState(() => { const d = new Date(); return { y: d.getFullYear(), m: d.getMonth() + 1 }; });
  const [approvals, setApprovals] = useState<any[]>([]);
  const [moderation, setModeration] = useState<any>(null);
  const [safety, setSafety] = useState<any>(null);
  const [audit, setAudit] = useState<any[]>([]);
  const [notice, setNotice] = useState("");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setErr("");
    try {
      const [a, p, j, ap, m, s, au] = await Promise.all([
        api.publishing.accounts(), api.publishing.platforms(), api.publishing.jobs(),
        api.approvals.list("PENDING"), api.moderation.dashboard(), api.safety.dashboard(),
        api.audit.list({ page_size: 12 }),
      ]);
      setAccounts(a); setPlatforms(p); setJobs(j); setApprovals(ap?.items || []);
      setModeration(m); setSafety(s); setAudit(au?.items || []);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => { api.publishing.calendar(month.y, month.m).then(setCalendar).catch(() => {}); }, [month]);

  async function connect(platform: string) {
    setNotice("");
    try {
      const r = await api.publishing.connect({ platform, redirect_uri: `${window.location.origin}/publishing` });
      if (r?.url) { window.location.href = r.url; return; }
      setNotice(`${platform}: ${r?.status || "not configured"}${r?.missing ? ` — set ${r.missing.join(", ")}` : ""}`);
    } catch (e: any) { setErr(String(e?.message || e)); }
  }

  if (loading) return <Loading label="Loading control centre" />;

  const published = jobs.filter((j) => j.state === "PUBLISHED");
  const failed = jobs.filter((j) => ["FAILED", "BLOCKED"].includes(j.state));

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Control Centre" subtitle="Accounts, schedule, approvals and governance. Nothing is published without your authorization.">
        <button className="btn btn-sm" type="button" onClick={() => void load()}><IconShield className="h-3.5 w-3.5" /> Refresh</button>
      </PageHeader>

      {err && <ErrorNote message={err} onRetry={() => void load()} />}
      {notice && <div className="rounded-lg px-4 py-2.5 text-[12px]" style={{ background: "var(--warn-soft)", color: "var(--warn)" }}>{notice}</div>}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Connected accounts" value={accounts.filter((a) => a.connection_status === "CONNECTED").length} hint={`${accounts.length} account record(s)`} />
        <Stat label="Published" value={published.length} tone="ok" hint="confirmed by platform result" />
        <Stat label="Pending approvals" value={approvals.length} tone={approvals.length ? "warn" : "default"} hint="public publishing waits" />
        <Stat label="Blocked uploads" value={failed.length} tone={failed.length ? "danger" : "default"} hint="see publishing jobs" />
      </div>

      <div className="flex flex-wrap gap-1 rounded-xl border p-1" style={{ borderColor: "var(--border)", background: "var(--surface)" }}>
        {([["accounts", "Social accounts"], ["calendar", "Publishing calendar"], ["approvals", "Approvals"], ["governance", "Governance"]] as const).map(([k, label]) => (
          <button key={k} type="button" onClick={() => setTab(k)}
            className="rounded-lg px-3.5 py-2 text-[12.5px] font-medium"
            style={tab === k ? { background: "var(--accent-soft)", color: "var(--accent)" } : { color: "var(--text-muted)" }}>
            {label}
          </button>
        ))}
      </div>

      {tab === "accounts" && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader title="Connected accounts" subtitle="Tokens are stored encrypted by the backend" />
            {accounts.length === 0 ? (
              <Empty title="No accounts connected" hint="Connect Instagram or YouTube. You need owner credentials in the backend environment first." />
            ) : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {accounts.map((a) => (
                  <li key={a.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
                    <div>
                      <div className="text-[12.5px] font-medium">{a.display_name || a.platform} <span className="faint">· {a.platform}</span></div>
                      <div className="text-[11px] faint">{a.platform_account_id} · checked {timeAgo(a.last_checked_at)}</div>
                      <div className="mt-1 flex flex-wrap gap-1">
                        <StatusChip status={a.connection_status} />
                        <span className="chip">{a.capability_status}</span>
                        {(a.granted_scopes || []).slice(0, 3).map((s: string) => <span key={s} className="chip">{s.split("/").pop()}</span>)}
                      </div>
                    </div>
                    <button className="btn btn-sm" type="button" onClick={async () => { await api.publishing.disconnect(a.id); await load(); }}>Disconnect</button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <Card>
            <CardHeader title="Connect a platform" subtitle="Official OAuth only" />
            <div className="space-y-2 p-4">
              {platforms.map((p) => (
                <div key={p.platform} className="rounded-lg border px-3 py-2.5" style={{ borderColor: "var(--border)" }}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[12.5px] font-medium">{p.name}</span>
                    <StatusChip status={p.credentials_configured ? "CONNECTED" : "NOT_CONFIGURED"} label={p.credentials_configured ? "ready" : "no keys"} />
                  </div>
                  <div className="mt-1 text-[10.5px] faint">{p.account_type} · {p.api_version}</div>
                  <button className="btn btn-sm mt-2 w-full" type="button" onClick={() => void connect(p.platform)}>
                    <IconLink className="h-3.5 w-3.5" /> Connect
                  </button>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {tab === "calendar" && <CalendarView month={month} setMonth={setMonth} items={calendar.items || []} jobs={jobs} />}

      {tab === "approvals" && (
        <Card>
          <CardHeader title="Unified approval centre" subtitle="One decision point for every sensitive action" action={<Link className="btn btn-sm" href="/approvals">Full approvals</Link>} />
          {approvals.length === 0 ? <Empty title="No pending approvals" hint="Requests from the Manager appear here." /> : (
            <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
              {approvals.map((a) => (
                <li key={a.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
                  <div>
                    <div className="text-[12.5px] font-medium">{a.approval_type.replaceAll("_", " ")}</div>
                    <div className="text-[11px] faint">{a.payload?.title || a.reason || "—"} · {timeAgo(a.created_at)}</div>
                  </div>
                  <div className="flex gap-2">
                    <button className="btn btn-sm" type="button" onClick={async () => { await api.approvals.reject(a.id); await load(); }}>Reject</button>
                    <button className="btn btn-primary btn-sm" type="button" onClick={async () => { await api.approvals.approve(a.id); await load(); }}>Approve</button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      {tab === "governance" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader title="Content safety" subtitle="Rule engine decisions, not guesses" />
            <div className="grid grid-cols-3 gap-2 p-4 text-center">
              {[["Passed", moderation?.passed, "var(--ok)"], ["Flagged", moderation?.flagged, "var(--warn)"], ["Blocked", moderation?.blocked, "var(--danger)"],
                ["Restricted", moderation?.restricted, "var(--text)"], ["Escalated", moderation?.restricted_escalation, "var(--danger)"], ["Reviews", moderation?.pending_reviews, "var(--warn)"]].map(([l, v, c]) => (
                <div key={String(l)} className="rounded-lg border py-2" style={{ borderColor: "var(--border)" }}>
                  <div className="text-[10px] uppercase faint">{l}</div>
                  <div className="text-lg font-semibold" style={{ color: c as string }}>{v ?? 0}</div>
                </div>
              ))}
            </div>
            <div className="flex justify-end px-4 pb-4"><Link className="btn btn-sm" href="/moderation">Open moderation</Link></div>
          </Card>
          <Card>
            <CardHeader title="Safety incidents" subtitle="Open incidents block publishing" action={<Link className="btn btn-sm" href="/safety">Open safety</Link>} />
            <div className="grid grid-cols-2 gap-2 p-4">
              {Object.entries(safety?.counts || safety || {}).slice(0, 6).map(([k, v]) => (
                <div key={k} className="rounded-lg border px-3 py-2" style={{ borderColor: "var(--border)" }}>
                  <div className="text-[10.5px] uppercase faint">{k.replaceAll("_", " ")}</div>
                  <div className="text-sm font-semibold">{typeof v === "object" ? "—" : String(v)}</div>
                </div>
              ))}
              {!safety && <Empty title="No safety data" hint="Safety dashboard returned no data." />}
            </div>
          </Card>
          <Card className="lg:col-span-2">
            <CardHeader title="Recent audit events" subtitle="Every sensitive action is recorded" action={<Link className="btn btn-sm" href="/audit">Full audit</Link>} />
            {audit.length === 0 ? <Empty title="No audit events" /> : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {audit.map((e) => (
                  <li key={e.id} className="flex items-center justify-between gap-3 px-5 py-2.5 text-[12px]">
                    <span className="truncate"><b>{e.action}</b> <span className="faint">by {e.actor_type}</span></span>
                    <span className="faint">{timeAgo(e.created_at)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      )}

      {tab === "accounts" && failed.length > 0 && (
        <Card>
          <CardHeader title="Failed or blocked uploads" subtitle="Independent status per platform" action={<Link className="btn btn-sm" href="/publishing">Publishing jobs</Link>} />
          <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
            {failed.slice(0, 5).map((j) => (
              <li key={j.id} className="flex items-center justify-between gap-3 px-5 py-2.5 text-[12px]">
                <span>{j.platform} · {j.error_code || j.state}</span>
                <span className="max-w-[50%] truncate faint">{j.error || "—"}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}

function CalendarView({ month, setMonth, items, jobs }: { month: { y: number; m: number }; setMonth: (m: { y: number; m: number }) => void; items: any[]; jobs: any[] }) {
  const first = new Date(month.y, month.m - 1, 1);
  const days = new Date(month.y, month.m, 0).getDate();
  const lead = first.getDay();
  const cells: (number | null)[] = [...Array(lead).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
  const byDay: Record<number, any[]> = {};
  for (const it of items) {
    const d = new Date(it.scheduled_for).getDate();
    (byDay[d] ||= []).push(it);
  }
  return (
    <Card>
      <div className="flex items-center justify-between border-b px-5 py-3" style={{ borderColor: "var(--border)" }}>
        <div className="flex items-center gap-2 text-[13px] font-semibold">
          <IconCalendar className="h-4 w-4" />
          {first.toLocaleDateString(undefined, { month: "long", year: "numeric" })}
        </div>
        <div className="flex gap-1">
          <button className="btn btn-sm" type="button" onClick={() => setMonth(month.m === 1 ? { y: month.y - 1, m: 12 } : { y: month.y, m: month.m - 1 })}>Prev</button>
          <button className="btn btn-sm" type="button" onClick={() => { const d = new Date(); setMonth({ y: d.getFullYear(), m: d.getMonth() + 1 }); }}>Today</button>
          <button className="btn btn-sm" type="button" onClick={() => setMonth(month.m === 12 ? { y: month.y + 1, m: 1 } : { y: month.y, m: month.m + 1 })}>Next</button>
        </div>
      </div>
      <div className="grid grid-cols-7 border-b text-center text-[10px] uppercase tracking-wide faint" style={{ borderColor: "var(--border)" }}>
        {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => <div key={d} className="py-1.5">{d}</div>)}
      </div>
      <div className="grid grid-cols-7">
        {cells.map((d, i) => (
          <div key={i} className="min-h-[92px] border-b border-r p-1.5 text-[11px]" style={{ borderColor: "var(--border)" }}>
            {d && (
              <>
                <div className="mb-1 faint">{d}</div>
                {(byDay[d] || []).map((it) => (
                  <div key={it.id} className="mb-1 truncate rounded px-1.5 py-0.5 text-[10px]"
                    style={{ background: "var(--accent-soft)", color: "var(--accent)" }} title={`${it.platform}: ${it.status}`}>
                    {it.platform} · {new Date(it.scheduled_for).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                  </div>
                ))}
              </>
            )}
          </div>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-3 px-5 py-3 text-[11px] faint">
        <span>{items.length} scheduled this month</span>
        <span>·</span>
        <span>{jobs.filter((j) => j.state === "PUBLISHED").length} published overall</span>
        {items.length === 0 && <span>· No schedule entries. Create a campaign with mode SCHEDULE in Publishing.</span>}
      </div>
    </Card>
  );
}
