"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import {
  Card, CardHeader, Drawer, Empty, ErrorNote, Loading, PageHeader, Progress, Stat, StatusChip, timeAgo,
} from "@/components/ui";
import { IconPlus, IconRefresh } from "@/components/icons";

export default function TasksPage() {
  const [items, setItems] = useState<any[]>([]);
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ title: "", task_type: "GENERIC_TASK", priority: 5 });
  const [detail, setDetail] = useState<any>(null);

  const load = useCallback(async () => {
    setErr("");
    try {
      const r = await api.tasks.list({ page_size: 100, status: status || undefined });
      setItems(r.items || []);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, [status]);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const t = setInterval(() => { void load(); }, 10000);
    return () => clearInterval(t);
  }, [load]);

  const filtered = useMemo(() => items.filter((t) =>
    !q || (t.title + t.task_type + t.status).toLowerCase().includes(q.toLowerCase())), [items, q]);

  async function create() {
    if (!form.title.trim()) return;
    setBusy("create"); setErr("");
    try {
      await api.tasks.create({ title: form.title, task_type: form.task_type, priority: Number(form.priority) || 5 });
      setForm({ title: "", task_type: "GENERIC_TASK", priority: 5 });
      setShowCreate(false);
      await load();
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(""); }
  }

  async function act(id: string, kind: "cancel" | "retry") {
    setBusy(id); setErr("");
    try {
      if (kind === "cancel") await api.tasks.cancel(id); else await api.tasks.retry(id);
      await load();
      if (detail?.id === id) setDetail(await api.tasks.get(id));
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(""); }
  }

  async function open(t: any) {
    setDetail(t);
    try { setDetail(await api.tasks.get(t.id)); } catch { /* keep the row */ }
  }

  if (loading) return <Loading label="Loading tasks" />;

  const counts = {
    running: items.filter((t) => t.status === "RUNNING").length,
    blocked: items.filter((t) => t.status === "BLOCKED").length,
    failed: items.filter((t) => t.status === "FAILED").length,
    done: items.filter((t) => t.status === "SUCCEEDED").length,
  };

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Task board" subtitle="Every manager, agent and workflow task with its real state and history.">
        <button className="btn btn-sm" type="button" onClick={() => void load()}><IconRefresh className="h-3.5 w-3.5" /> Refresh</button>
        <button className="btn btn-primary btn-sm" type="button" onClick={() => setShowCreate((v) => !v)}>
          <IconPlus className="h-3.5 w-3.5" /> New task
        </button>
      </PageHeader>

      {err && <ErrorNote message={err} onRetry={() => void load()} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Running" value={counts.running} hint="executing now" />
        <Stat label="Blocked" value={counts.blocked} tone={counts.blocked ? "warn" : "default"} hint="waiting on an input" />
        <Stat label="Failed" value={counts.failed} tone={counts.failed ? "danger" : "default"} hint="can be retried" />
        <Stat label="Succeeded" value={counts.done} tone="ok" hint={`${items.length} total`} />
      </div>

      {showCreate && (
        <Card>
          <CardHeader title="New task" subtitle="A manual task runs through the same state machine" />
          <div className="grid gap-2 p-4 sm:grid-cols-[1fr_200px_120px_auto]">
            <input className="input" placeholder="Task title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} aria-label="Task title" />
            <input className="input" placeholder="Task type" value={form.task_type} onChange={(e) => setForm({ ...form, task_type: e.target.value })} aria-label="Task type" />
            <input className="input" type="number" min={1} max={10} value={form.priority} onChange={(e) => setForm({ ...form, priority: Number(e.target.value) })} aria-label="Priority" />
            <button className="btn btn-primary" type="button" disabled={busy === "create" || !form.title.trim()} onClick={() => void create()}>
              {busy === "create" ? "Creating…" : "Create"}
            </button>
          </div>
        </Card>
      )}

      <Card>
        <CardHeader title="Tasks" subtitle={`${filtered.length} shown`} action={
          <div className="flex flex-wrap gap-2">
            <input className="input w-44" placeholder="Search tasks" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search tasks" />
            <select className="select w-36" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status">
              <option value="">All statuses</option>
              {["RUNNING", "QUEUED", "WAITING_FOR_APPROVAL", "SUCCEEDED", "FAILED", "BLOCKED", "CANCELLED"].map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
        } />
        {filtered.length === 0 ? <Empty title="No tasks" hint="Start a workflow or create a task." /> : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[12px]">
              <thead className="text-[10.5px] faint">
                <tr className="border-b" style={{ borderColor: "var(--border)" }}>
                  <th className="px-4 py-2.5 font-medium">Task</th>
                  <th className="px-4 py-2.5 font-medium">Type</th>
                  <th className="px-4 py-2.5 font-medium">Status</th>
                  <th className="px-4 py-2.5 font-medium">Progress</th>
                  <th className="px-4 py-2.5 font-medium">Created</th>
                  <th className="px-4 py-2.5 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((t) => (
                  <tr key={t.id} className="border-b last:border-0 hover:bg-[var(--surface-2)]" style={{ borderColor: "var(--border)" }}>
                    <td className="max-w-[300px] px-4 py-2.5">
                      <button type="button" className="truncate text-left font-medium hover:underline" onClick={() => void open(t)}>{t.title}</button>
                      {t.error_code && <div className="text-[10.5px]" style={{ color: "var(--danger)" }}>{t.error_code}</div>}
                    </td>
                    <td className="px-4 py-2.5 faint">{t.task_type}</td>
                    <td className="px-4 py-2.5"><StatusChip status={t.status} /></td>
                    <td className="min-w-[120px] px-4 py-2.5"><Progress value={t.progress || 0} /><span className="text-[10px] faint">{t.progress || 0}%</span></td>
                    <td className="px-4 py-2.5 faint">{timeAgo(t.created_at)}</td>
                    <td className="px-4 py-2.5">
                      <div className="flex justify-end gap-1.5">
                        {!["SUCCEEDED", "CANCELLED"].includes(t.status) && (
                          <button className="btn btn-sm" type="button" disabled={busy === t.id} onClick={() => void act(t.id, "cancel")}>Cancel</button>
                        )}
                        {["FAILED", "BLOCKED"].includes(t.status) && (
                          <button className="btn btn-sm" type="button" disabled={busy === t.id} onClick={() => void act(t.id, "retry")}>Retry</button>
                        )}
                        <button className="btn btn-ghost btn-sm" type="button" onClick={() => void open(t)}>Open</button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Drawer open={!!detail} onClose={() => setDetail(null)} title={detail?.title || "Task"} subtitle={detail?.task_type}>
        {detail && (
          <div className="space-y-4 text-[12px]">
            <div className="flex flex-wrap items-center gap-2">
              <StatusChip status={detail.status} />
              <span className="chip">priority {detail.priority}</span>
              <span className="chip">{detail.progress || 0}%</span>
              <span className="chip">retries {detail.retry_count}/{detail.max_retries}</span>
            </div>
            {detail.error_message && (
              <div className="rounded-xl px-3.5 py-2.5" style={{ background: "var(--danger-soft)", color: "var(--danger)" }}>
                <b>{detail.error_code}</b> — {detail.error_message}
              </div>
            )}
            <div>
              <div className="mb-1.5 text-[11px] font-medium faint">Input</div>
              <pre className="max-h-40 overflow-auto rounded-xl px-3 py-2 text-[10.5px]" style={{ background: "var(--surface-2)", color: "var(--text-muted)" }}>
                {JSON.stringify(detail.input_payload || {}, null, 2)}
              </pre>
            </div>
            <div>
              <div className="mb-1.5 text-[11px] font-medium faint">Output</div>
              <pre className="max-h-52 overflow-auto rounded-xl px-3 py-2 text-[10.5px]" style={{ background: "var(--surface-2)", color: "var(--text-muted)" }}>
                {JSON.stringify(detail.output_payload || {}, null, 2).slice(0, 4000)}
              </pre>
            </div>
            <div>
              <div className="mb-1.5 text-[11px] font-medium faint">Event history</div>
              {(detail.events || []).length ? (
                <ol className="relative space-y-2.5 border-l pl-4" style={{ borderColor: "var(--border)" }}>
                  {detail.events.map((e: any) => (
                    <li key={e.id} className="relative">
                      <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full border-2" style={{ borderColor: "var(--accent)", background: "var(--surface)" }} />
                      <div className="text-[11.5px] font-medium">{e.event_type} <span className="faint">· {e.actor_type}</span></div>
                      <div className="text-[10.5px] muted">{e.message || "—"}</div>
                      <div className="text-[10px] faint">{timeAgo(e.created_at)}</div>
                    </li>
                  ))}
                </ol>
              ) : <p className="muted">No events yet.</p>}
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}
