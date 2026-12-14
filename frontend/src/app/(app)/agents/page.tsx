"use client";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, Stat, StatusChip, timeAgo } from "@/components/ui";
import { IconSearch } from "@/components/icons";

export default function WorkforcePage() {
  const [agents, setAgents] = useState<any[]>([]);
  const [tasks, setTasks] = useState<any[]>([]);
  const [workflows, setWorkflows] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [a, t, w] = await Promise.all([api.agents.list(), api.tasks.list({ page_size: 100 }), api.workflows.list()]);
      setAgents(a); setTasks(t?.items || []); setWorkflows(w);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function toggle(a: any) {
    setBusy(a.id);
    try {
      if (a.status === "ACTIVE") await api.agents.deactivate(a.id);
      else await api.agents.activate(a.id);
      await load();
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(null); }
  }

  const byAgent = useMemo(() => {
    const m: Record<string, any[]> = {};
    for (const t of tasks) if (t.agent_id) (m[t.agent_id] ||= []).push(t);
    return m;
  }, [tasks]);

  const filtered = agents.filter((a) =>
    !q || (a.name + a.agent_key + (a.capabilities || []).join(" ")).toLowerCase().includes(q.toLowerCase()));

  if (loading) return <Loading label="Loading workforce" />;

  const active = agents.filter((a) => a.status === "ACTIVE").length;
  const running = tasks.filter((t) => t.status === "RUNNING").length;
  const failed = tasks.filter((t) => ["FAILED", "BLOCKED"].includes(t.status)).length;

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="AI Workforce" subtitle="Agents are discovered from backend registration. Status and tasks come from real records.">
        <div className="relative">
          <IconSearch className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 faint" />
          <input className="input w-56 pl-8" placeholder="Search agents" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search agents" />
        </div>
        <button className="btn btn-sm" type="button" onClick={async () => { await api.agents.resumeAll(); await load(); }}>Resume all</button>
        <button className="btn btn-sm" type="button" onClick={async () => { await api.agents.pauseAll(); await load(); }}>Pause all</button>
      </PageHeader>

      {err && <ErrorNote message={err} onRetry={() => void load()} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Registered agents" value={agents.length} hint="from the registry" />
        <Stat label="Active" value={active} tone="ok" hint={`${agents.length - active} inactive`} />
        <Stat label="Tasks running" value={running} hint={`${tasks.length} recent tasks`} />
        <Stat label="Failed or blocked" value={failed} tone={failed ? "danger" : "default"} hint="needs review" />
      </div>

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {filtered.map((a) => {
          const agentTasks = byAgent[a.id] || [];
          const current = agentTasks.find((t) => t.status === "RUNNING");
          const last = agentTasks[0];
          const wf = current && workflows.find((w) => w.id === current.input_payload?.workflow_id);
          return (
            <Card key={a.id} className="flex flex-col">
              <div className="flex items-start gap-3 px-4 py-3.5">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-[11px] font-bold"
                  style={{ background: a.status === "ACTIVE" ? "var(--accent-soft)" : "var(--surface-2)",
                    color: a.status === "ACTIVE" ? "var(--accent)" : "var(--text-faint)" }}>
                  {a.name.split(" ").map((w: string) => w[0]).slice(0, 2).join("")}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="truncate text-[13px] font-semibold">{a.name}</h3>
                    <StatusChip status={a.status} />
                  </div>
                  <p className="mt-0.5 line-clamp-2 text-[11.5px] muted">{a.description || "No description."}</p>
                </div>
              </div>
              <div className="space-y-2 border-t px-4 py-3 text-[11.5px]" style={{ borderColor: "var(--border)" }}>
                <div className="flex items-center justify-between">
                  <span className="faint">Health</span><StatusChip status={a.health_status} label={a.health_status?.toLowerCase()} />
                </div>
                <div className="flex items-center justify-between">
                  <span className="faint">Current task</span>
                  <span className="max-w-[60%] truncate text-right">{current?.title || "idle"}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="faint">Workflow</span>
                  <span className="max-w-[60%] truncate text-right">
                    {wf ? <Link href={`/workflows?run=${wf.id}`} style={{ color: "var(--accent)" }}>{wf.title}</Link> : "—"}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="faint">Last run</span><span>{timeAgo(last?.created_at || a.last_execution_at)}</span>
                </div>
                <div className="flex flex-wrap gap-1 pt-1">
                  {(a.capabilities || []).slice(0, 6).map((c: string) => <span key={c} className="chip">{c}</span>)}
                </div>
                {(last?.error_message) && (
                  <div className="rounded-md px-2 py-1.5 text-[10.5px]" style={{ background: "var(--danger-soft)", color: "var(--danger)" }}>
                    {last.error_message.slice(0, 160)}
                  </div>
                )}
              </div>
              <div className="mt-auto flex items-center justify-between border-t px-4 py-2.5" style={{ borderColor: "var(--border)" }}>
                <span className="text-[10.5px] faint">v{a.version} · {agentTasks.length} task(s)</span>
                <button className="btn btn-sm" type="button" disabled={busy === a.id} onClick={() => void toggle(a)}>
                  {a.status === "ACTIVE" ? "Deactivate" : "Activate"}
                </button>
              </div>
            </Card>
          );
        })}
      </div>
      {filtered.length === 0 && <Card><Empty title="No matching agents" hint="Clear the search to see the full workforce." /></Card>}

      <Card>
        <CardHeader title="Execution history" subtitle="Recent agent tasks and outcomes" action={<Link className="btn btn-sm" href="/tasks">All tasks</Link>} />
        {tasks.length === 0 ? <Empty title="No tasks yet" hint="Start a workflow to give the workforce work." /> : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[12px]">
              <thead className="text-[10.5px] uppercase tracking-wide faint">
                <tr className="border-b" style={{ borderColor: "var(--border)" }}>
                  <th className="px-4 py-2 font-medium">Task</th><th className="px-4 py-2 font-medium">Type</th>
                  <th className="px-4 py-2 font-medium">Status</th><th className="px-4 py-2 font-medium">Progress</th>
                  <th className="px-4 py-2 font-medium">Created</th>
                </tr>
              </thead>
              <tbody>
                {tasks.slice(0, 15).map((t) => (
                  <tr key={t.id} className="border-b last:border-0" style={{ borderColor: "var(--border)" }}>
                    <td className="max-w-[280px] truncate px-4 py-2">{t.title}</td>
                    <td className="px-4 py-2 faint">{t.task_type}</td>
                    <td className="px-4 py-2"><StatusChip status={t.status} /></td>
                    <td className="px-4 py-2">{t.progress ?? 0}%</td>
                    <td className="px-4 py-2 faint">{timeAgo(t.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
