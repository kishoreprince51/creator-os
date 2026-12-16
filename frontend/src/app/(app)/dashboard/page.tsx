"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useSession } from "@/lib/session";
import { CommandComposer } from "@/components/CommandComposer";
import { WorkflowPipeline } from "@/components/WorkflowPipeline";
import { Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, Stat, StatusChip, timeAgo } from "@/components/ui";
import {
  IconActivity, IconAlert, IconArrow, IconBell, IconCube, IconPlay, IconUsers,
} from "@/components/icons";

export default function OverviewPage() {
  const user = useSession();
  const [data, setData] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [workflows, setWorkflows] = useState<any[]>([]);
  const [agents, setAgents] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);
  const [publishing, setPublishing] = useState<any>(null);
  const [content, setContent] = useState<any[]>([]);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [media, setMedia] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setErr("");
    try {
      const [d, h, w, a, ap, p, c, n, m] = await Promise.all([
        api.dashboard(), api.health(), api.workflows.list(), api.agents.list(),
        api.approvals.list("PENDING"), api.publishing.dashboard(), api.creator.listProjects(),
        api.notifications.list({ page_size: 5 }), api.media.list(),
      ]);
      setData(d); setHealth(h); setWorkflows(w); setAgents(a); setApprovals(ap?.items || []);
      setPublishing(p); setContent(c?.items || c || []); setNotifications(n?.items || []); setMedia(m || []);
    } catch (e: any) {
      setErr(String(e?.message || e));
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const t = setInterval(() => {
      api.workflows.list().then(setWorkflows).catch(() => {});
      api.agents.list().then(setAgents).catch(() => {});
    }, 8000);
    return () => clearInterval(t);
  }, []);

  if (loading) return <Loading label="Loading your command centre" />;
  if (err) return <ErrorNote message={err} onRetry={() => void load()} />;

  const active = workflows.find((w) => ["RUNNING", "WAITING_FOR_APPROVAL", "PLANNING"].includes(w.status));
  const blocked = workflows.filter((w) => ["BLOCKED", "FAILED"].includes(w.status));
  const first = (user?.full_name || user?.email || "Boss").split(/[ @]/)[0];
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  const healthy = health?.components?.filter((c: any) => c.status === "healthy").length || 0;
  const total = health?.components?.length || 0;
  const manager = agents.find((a) => a.agent_key === "manager");
  const activeAgents = agents.filter((a) => a.status === "ACTIVE");
  const videos = media.filter((m) => m.media_type === "video").concat(media.filter((m) => m.media_type !== "video")).slice(0, 3);

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title={`${greeting}, ${first}`} subtitle="Type one command. The Manager plans it, the workforce runs it, and you approve publishing.">
        <span className="chip">{new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })}</span>
        <StatusChip status={health?.status === "healthy" ? "ACTIVE" : "DEGRADED"} label={`${healthy}/${total} systems healthy`} />
      </PageHeader>

      <div className="relative">
        <div className="pointer-events-none absolute -inset-x-6 -top-6 bottom-0 -z-10 rounded-3xl opacity-70"
          style={{ background: "radial-gradient(600px 160px at 15% 0%, var(--accent-soft), transparent 70%)" }} />
        <CommandComposer />
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Active productions" value={data?.active_projects ?? 0} hint={`${data?.total_projects ?? 0} projects in total`} />
        <Stat label="Running tasks" value={data?.running_tasks ?? 0} hint={`${activeAgents.length} agents active`} />
        <Stat label="Pending approvals" value={approvals.length} hint={approvals.length ? "Waiting for your decision" : "Nothing waiting"} tone={approvals.length ? "warn" : "default"} />
        <Stat label="Published" value={publishing?.published ?? 0} hint={`${publishing?.failed ?? 0} failed · ${publishing?.not_configured ?? 0} not configured`} tone={publishing?.published ? "ok" : "default"} />
      </div>

      <div className="grid gap-4 xl:grid-cols-[1fr_340px]">
        <Card>
          <CardHeader title="Current production" subtitle={active ? active.title : blocked.length ? `${blocked.length} production(s) need an input` : "No production is running"}
            action={<Link className="btn btn-sm" href={active ? `/workflows?run=${active.id}` : "/workflows"}>Open workflow <IconArrow className="h-3 w-3" /></Link>} />
          {active ? (
            <div className="px-5 py-4">
              <div className="mb-4 flex flex-wrap items-center gap-1.5 text-[11.5px] muted">
                <StatusChip status={active.status} />
                <span className="chip">{active.content_type?.replaceAll("_", " ")}</span>
                <span className="chip">{active.language?.toUpperCase()}</span>
                <span className="chip">{active.target_duration}s</span>
                {(active.platforms || []).map((p: string) => <span key={p} className="chip chip-info">{p}</span>)}
              </div>
              <div className="overflow-x-auto pb-1">
                <WorkflowPipeline stages={active.stages} selectedKey={active.current_stage} />
              </div>
            </div>
          ) : blocked.length ? (
            <div className="space-y-2 px-5 py-4">
              {blocked.slice(0, 3).map((w) => (
                <Link key={w.id} href={`/workflows?run=${w.id}`}
                  className="flex items-start gap-3 rounded-xl border px-3.5 py-3 transition-colors hover:bg-[var(--surface-2)]"
                  style={{ borderColor: "var(--border)" }}>
                  <IconAlert className="mt-0.5 h-4 w-4 shrink-0" style={{ color: "var(--warn)" }} />
                  <div className="min-w-0">
                    <div className="truncate text-[12.5px] font-medium">{w.title}</div>
                    <div className="mt-0.5 text-[11.5px] muted">{w.blockers?.[0]?.stage}: {w.blockers?.[0]?.reason}</div>
                  </div>
                </Link>
              ))}
            </div>
          ) : (
            <Empty title="No active production" hint="Type a command above and press Run full workflow. The Manager will plan and start it." />
          )}
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader title="Manager status" subtitle="Central orchestrator" action={manager ? <StatusChip status={manager.status} /> : undefined} />
            <div className="space-y-2.5 px-5 py-4 text-[12px]">
              <div className="flex items-center gap-3">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl" style={{ background: "var(--accent-soft)", color: "var(--accent)" }}>
                  <IconActivity className="h-4 w-4" />
                </span>
                <div>
                  <div className="font-medium">{manager?.name || "Manager Agent"}</div>
                  <div className="text-[11px] faint">{manager?.description || "No manager record found."}</div>
                </div>
              </div>
              <Row label="Active workflows" value={workflows.filter((w) => w.status === "RUNNING").length} />
              <Row label="Waiting for approval" value={workflows.filter((w) => w.status === "WAITING_FOR_APPROVAL").length} />
              <Row label="Blocked runs" value={blocked.length} tone={blocked.length ? "var(--warn)" : undefined} />
              <Link href="/workflows" className="btn btn-sm mt-1 w-full">Open workflows</Link>
            </div>
          </Card>

          <Card>
            <CardHeader title="Pending approvals" subtitle="Publishing waits for you" action={<Link className="btn btn-sm" href="/approvals">Open</Link>} />
            {approvals.length === 0 ? (
              <Empty title="Nothing to approve" hint="Requests appear here when a production is ready." />
            ) : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {approvals.slice(0, 3).map((a: any) => (
                  <li key={a.id} className="flex items-center justify-between gap-3 px-5 py-2.5">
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
        </div>
      </div>

      <Card>
        <CardHeader title="Active agents" subtitle="Live workforce status from the backend registry"
          action={<Link className="btn btn-sm" href="/agents">Open workforce <IconArrow className="h-3 w-3" /></Link>} />
        <div className="grid gap-2 p-4 sm:grid-cols-2 xl:grid-cols-4">
          {(activeAgents.length ? activeAgents : agents.slice(0, 8)).slice(0, 8).map((a) => (
            <Link key={a.id} href="/agents"
              className="flex items-center gap-3 rounded-xl border px-3 py-2.5 transition-colors hover:bg-[var(--surface-2)]"
              style={{ borderColor: "var(--border)" }}>
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-[10.5px] font-bold"
                style={{ background: "var(--accent-soft)", color: "var(--accent)" }}>
                {a.name.split(" ").slice(0, 2).map((w: string) => w[0]).join("")}
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-[12px] font-medium">{a.name}</span>
                  <StatusChip status={a.status} />
                </div>
                <div className="truncate text-[10.5px] faint">{a.current_task_id ? "working on a task" : (a.capabilities || []).slice(0, 3).join(" · ")}</div>
              </div>
            </Link>
          ))}
        </div>
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Recent videos and assets" subtitle="From the media library"
            action={<Link className="btn btn-sm" href="/studio">Open studio</Link>} />
          {videos.length === 0 ? (
            <Empty title="No videos yet" hint="Upload a video in Content Studio, or let a workflow produce one." />
          ) : (
            <div className="grid gap-3 p-4 sm:grid-cols-3">
              {videos.map((m) => (
                <div key={m.id} className="overflow-hidden rounded-xl border" style={{ borderColor: "var(--border)" }}>
                  <div className="relative flex aspect-video items-center justify-center overflow-hidden" style={{ background: "linear-gradient(135deg, var(--accent-soft), var(--surface-2))" }}>
                    {m.media_type === "video" ? (
                      <video className="h-full w-full object-cover" preload="metadata" muted playsInline
                        src={api.media.contentUrl(m.id)} aria-label={m.filename} />
                    ) : m.media_type === "image" ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img className="h-full w-full object-cover" src={api.media.contentUrl(m.id)} alt={m.filename} />
                    ) : (
                      <IconCube className="h-7 w-7" style={{ color: "var(--accent)" }} />
                    )}
                    <span className="absolute bottom-1.5 right-1.5 rounded-md bg-black/65 px-1.5 py-0.5 text-[9.5px] font-medium text-white">
                      {m.media_type}
                    </span>
                  </div>
                  <div className="p-2.5">
                    <div className="truncate text-[11.5px] font-medium">{m.filename}</div>
                    <div className="mt-0.5 flex items-center justify-between text-[10px] faint">
                      <span>{m.duration ? `${Math.round(m.duration)}s` : `${(m.file_size / 1024 / 1024).toFixed(1)} MB`}</span>
                      <span>{timeAgo(m.created_at)}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader title="Notifications" subtitle="Recent system events" action={<Link className="btn btn-sm" href="/notifications">All</Link>} />
            {notifications.length === 0 ? (
              <Empty title="No notifications" hint="Workflow and approval events will appear here." />
            ) : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {notifications.slice(0, 4).map((n: any) => (
                  <li key={n.id} className="flex items-start gap-2.5 px-4 py-2.5">
                    <IconBell className="mt-0.5 h-3.5 w-3.5 shrink-0" style={{ color: n.level === "warning" ? "var(--warn)" : "var(--text-faint)" }} />
                    <div className="min-w-0">
                      <div className="truncate text-[12px] font-medium">{n.title}</div>
                      <div className="line-clamp-2 text-[10.5px] muted">{n.message}</div>
                      <div className="text-[10px] faint">{timeAgo(n.created_at)}</div>
                    </div>
                    {!n.read && <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: "var(--accent)" }} />}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <CardHeader title="System health" subtitle="Measured from the backend" />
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
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Recent content" subtitle="Creative projects from the studio" action={<Link className="btn btn-sm" href="/studio">Open studio</Link>} />
          {content.length === 0 ? <Empty title="No content yet" hint="Run a workflow to create your first production." /> : (
            <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
              {content.slice(0, 5).map((p: any) => (
                <li key={p.id} className="flex items-center justify-between gap-3 px-5 py-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg" style={{ background: "var(--surface-2)" }}>
                      <IconPlay className="h-3.5 w-3.5 muted" />
                    </span>
                    <div className="min-w-0">
                      <div className="truncate text-[12.5px] font-medium">{p.title}</div>
                      <div className="text-[11px] faint">{p.content_type || "video"} · {p.language || "en"} · {timeAgo(p.created_at)}</div>
                    </div>
                  </div>
                  <StatusChip status={p.status} />
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card>
          <CardHeader title="Publishing status" subtitle="From stored platform results" action={<Link className="btn btn-sm" href="/control">Control Centre</Link>} />
          <div className="grid grid-cols-2 gap-2 p-4">
            {[
              ["Published", publishing?.published, "ok"], ["Processing", publishing?.processing, "info"],
              ["Scheduled", publishing?.scheduled, "warn"], ["Failed", publishing?.failed, "danger"],
            ].map(([label, value, tone]) => (
              <div key={String(label)} className="rounded-xl border px-3 py-2.5" style={{ borderColor: "var(--border)" }}>
                <div className="text-[10.5px] faint">{label}</div>
                <div className="mt-0.5 text-lg font-semibold" style={{ color: value ? (tone === "ok" ? "var(--ok)" : tone === "danger" ? "var(--danger)" : "var(--text)") : "var(--text-faint)" }}>{value ?? 0}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

function Row({ label, value, tone }: { label: string; value: React.ReactNode; tone?: string }) {
  return (
    <div className="flex items-center justify-between">
      <span className="muted">{label}</span>
      <span className="font-semibold" style={{ color: tone }}>{value}</span>
    </div>
  );
}
