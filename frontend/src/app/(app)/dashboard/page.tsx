"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useSession } from "@/lib/session";
import { CommandComposer } from "@/components/CommandComposer";
import { Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, Progress, Stat, StatusChip, timeAgo } from "@/components/ui";
import { IconAlert, IconArrow, IconCheck, IconClock, IconPlay } from "@/components/icons";

export default function OverviewPage() {
  const user = useSession();
  const [data, setData] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [workflows, setWorkflows] = useState<any[]>([]);
  const [agents, setAgents] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any>(null);
  const [publishing, setPublishing] = useState<any>(null);
  const [content, setContent] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setErr("");
    try {
      const [d, h, w, a, ap, p, c] = await Promise.all([
        api.dashboard(), api.health(), api.workflows.list(), api.agents.list(),
        api.approvals.list("PENDING"), api.publishing.dashboard(), api.creator.listProjects(),
      ]);
      setData(d); setHealth(h); setWorkflows(w); setAgents(a); setApprovals(ap); setPublishing(p); setContent(c?.items || c || []);
    } catch (e: any) {
      setErr(String(e?.message || e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const t = setInterval(() => { api.workflows.list().then(setWorkflows).catch(() => {}); }, 8000);
    return () => clearInterval(t);
  }, []);

  if (loading) return <Loading label="Loading your command centre" />;
  if (err) return <ErrorNote message={err} onRetry={() => void load()} />;

  const active = workflows.find((w) => ["RUNNING", "WAITING_FOR_APPROVAL", "PLANNING"].includes(w.status));
  const blocked = workflows.filter((w) => ["BLOCKED", "FAILED"].includes(w.status));
  const pending = approvals?.items || [];
  const first = (user?.full_name || user?.email || "Boss").split(/[ @]/)[0];
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  const healthy = health?.components?.filter((c: any) => c.status === "healthy").length || 0;
  const total = health?.components?.length || 0;

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title={`${greeting}, ${first}`} subtitle="One command starts the whole production. You keep the final say on publishing.">
        <span className="chip">{new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })}</span>
        <StatusChip status={health?.status === "healthy" ? "ACTIVE" : "DEGRADED"} label={`${healthy}/${total} systems healthy`} />
      </PageHeader>

      <CommandComposer />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Active productions" value={data?.active_projects ?? 0} hint={`${data?.total_projects ?? 0} projects in total`} />
        <Stat label="Running tasks" value={data?.running_tasks ?? 0} hint={`${agents.filter((a) => a.status === "ACTIVE").length} agents active`} />
        <Stat label="Pending approvals" value={pending.length} hint={pending.length ? "Waiting for your decision" : "Nothing waiting"} tone={pending.length ? "warn" : "default"} />
        <Stat label="Published" value={publishing?.published ?? 0} hint={`${publishing?.failed ?? 0} failed · ${publishing?.not_configured ?? 0} not configured`} tone={publishing?.published ? "ok" : "default"} />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Active workflow" subtitle={active ? active.title : "No production is running"}
            action={<Link className="btn btn-sm" href="/workflows">All workflows <IconArrow className="h-3 w-3" /></Link>} />
          {active ? (
            <div className="px-5 py-4">
              <div className="mb-3 flex flex-wrap items-center gap-2 text-[11.5px] muted">
                <StatusChip status={active.status} />
                <span>{active.content_type?.replaceAll("_", " ")}</span>
                <span>·</span><span>{active.language?.toUpperCase()}</span>
                <span>·</span><span>{active.target_duration}s</span>
                <span>·</span><span>{(active.platforms || []).join(", ")}</span>
              </div>
              <StageBar stages={active.stages} />
              <div className="mt-4 flex items-center justify-between text-[11.5px]">
                <span className="muted">Current stage: <b>{active.current_stage || "done"}</b></span>
                <Link href={`/workflows?run=${active.id}`} className="font-medium" style={{ color: "var(--accent)" }}>Open live run →</Link>
              </div>
            </div>
          ) : blocked.length ? (
            <div className="px-5 py-4">
              <div className="mb-2 text-[12px]" style={{ color: "var(--warn)" }}>
                <IconAlert className="mr-1 inline h-3.5 w-3.5" />
                {blocked.length} production(s) need an input before they can continue.
              </div>
              {blocked.slice(0, 2).map((w) => (
                <Link key={w.id} href={`/workflows?run=${w.id}`} className="mb-1.5 block rounded-lg border px-3 py-2 text-[12px] hover:bg-[var(--surface-2)]" style={{ borderColor: "var(--border)" }}>
                  <b>{w.title}</b> — {w.blockers?.[0]?.reason || "Blocked"}
                </Link>
              ))}
            </div>
          ) : (
            <Empty title="No active production" hint="Type a command above and press Run full workflow. The Manager will plan and start it." />
          )}
        </Card>

        <Card>
          <CardHeader title="Pending approvals" subtitle="Public publishing always needs you" action={<Link className="btn btn-sm" href="/approvals">Open</Link>} />
          {pending.length === 0 ? (
            <Empty title="Nothing to approve" hint="Approval requests appear here when a production is ready." />
          ) : (
            <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
              {pending.slice(0, 4).map((a: any) => (
                <li key={a.id} className="flex items-center justify-between gap-3 px-5 py-3">
                  <div className="min-w-0">
                    <div className="truncate text-[12.5px] font-medium">{a.approval_type.replaceAll("_", " ")}</div>
                    <div className="text-[11px] faint">{a.payload?.title || a.reason || timeAgo(a.created_at)}</div>
                  </div>
                  <StatusChip status="PENDING" />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Agent activity" subtitle="Live workforce from backend registration"
            action={<Link className="btn btn-sm" href="/agents">Open workforce</Link>} />
          <div className="grid gap-2 p-4 sm:grid-cols-2">
            {agents.slice(0, 6).map((a) => (
              <div key={a.id} className="flex items-start gap-3 rounded-lg border px-3 py-2.5" style={{ borderColor: "var(--border)" }}>
                <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-[11px] font-bold"
                  style={{ background: "var(--surface-2)", color: "var(--text-muted)" }}>{a.name.slice(0, 2).toUpperCase()}</div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-[12.5px] font-medium">{a.name}</span>
                    <StatusChip status={a.status} />
                  </div>
                  <div className="truncate text-[11px] faint">{(a.capabilities || []).slice(0, 4).join(" · ") || "no capabilities"}</div>
                </div>
              </div>
            ))}
            {agents.length === 0 && <Empty title="No agents registered" hint="Agents are seeded from the backend registry." />}
          </div>
        </Card>

        <Card>
          <CardHeader title="System health" subtitle="Measured from the backend" action={<span className="chip">{health?.status}</span>} />
          <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
            {(health?.components || []).map((c: any) => (
              <li key={c.name} className="flex items-center justify-between px-5 py-2.5 text-[12px]">
                <span className="capitalize muted">{c.name}</span>
                <StatusChip status={c.status === "healthy" ? "ACTIVE" : c.status === "degraded" ? "DEGRADED" : "FAILED"} label={c.status} />
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Recent content" subtitle="Creative projects from the studio"
            action={<Link className="btn btn-sm" href="/studio">Open studio</Link>} />
          {content.length === 0 ? (
            <Empty title="No content yet" hint="Run a workflow to create your first production." />
          ) : (
            <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
              {content.slice(0, 5).map((p: any) => (
                <li key={p.id} className="flex items-center justify-between gap-3 px-5 py-3">
                  <div className="min-w-0">
                    <div className="truncate text-[12.5px] font-medium">{p.title}</div>
                    <div className="text-[11px] faint">{p.content_type || "video"} · {p.language || "en"} · {timeAgo(p.created_at)}</div>
                  </div>
                  <StatusChip status={p.status} />
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card>
          <CardHeader title="Publishing status" subtitle="From stored platform results" action={<Link className="btn btn-sm" href="/control">Control</Link>} />
          <div className="grid grid-cols-2 gap-2 p-4">
            {[
              ["Published", publishing?.published, "ok"],
              ["Processing", publishing?.processing, "info"],
              ["Scheduled", publishing?.scheduled, "warn"],
              ["Failed", publishing?.failed, "danger"],
            ].map(([label, value, tone]) => (
              <div key={String(label)} className="rounded-lg border px-3 py-2" style={{ borderColor: "var(--border)" }}>
                <div className="text-[10.5px] uppercase tracking-wide faint">{label}</div>
                <div className="text-lg font-semibold" style={{
                  color: value ? (tone === "ok" ? "var(--ok)" : tone === "danger" ? "var(--danger)" : "var(--text)") : "var(--text-faint)",
                }}>{value ?? 0}</div>
              </div>
            ))}
          </div>
          <div className="flex items-center gap-2 px-4 pb-4 text-[11px] faint">
            <IconClock className="h-3.5 w-3.5" /> Status is stored, never simulated.
          </div>
        </Card>
      </div>
    </div>
  );
}

function StageBar({ stages }: { stages: any[] }) {
  const done = stages.filter((s) => s.status === "SUCCEEDED").length;
  const pct = Math.round((done / Math.max(1, stages.length)) * 100);
  return (
    <div>
      <div className="mb-2 flex items-center justify-between text-[11px] faint">
        <span>{done} of {stages.length} stages done</span><span>{pct}%</span>
      </div>
      <Progress value={pct} />
      <div className="mt-3 flex flex-wrap gap-1.5">
        {stages.map((s: any) => (
          <span key={s.id} className={`chip ${
            s.status === "SUCCEEDED" ? "chip-ok" : s.status === "RUNNING" ? "chip-info"
              : s.status === "BLOCKED" ? "chip-warn" : s.status === "FAILED" ? "chip-danger" : ""
          }`} title={s.error_message || ""}>
            {s.status === "SUCCEEDED" ? <IconCheck className="h-3 w-3" /> : s.status === "RUNNING" ? <IconPlay className="h-3 w-3" /> : null}
            {s.name}
          </span>
        ))}
      </div>
    </div>
  );
}
