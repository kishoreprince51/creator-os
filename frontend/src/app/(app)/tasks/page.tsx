"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function TasksPage() {
  const [items, setItems] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [title, setTitle] = useState("");
  const [taskType, setTaskType] = useState("GENERIC_TASK");

  async function load() {
    try {
      const r = await api.tasks.list({ page_size: 50 });
      setItems(r.items || []);
    } catch (e: any) { setErr(e.message); }
  }
  useEffect(() => { load(); }, []);

  async function create() {
    if (!title) return;
    await api.tasks.create({ title, task_type: taskType, priority: 5 });
    setTitle("");
    load();
  }

  async function cancel(id: string) { await api.tasks.cancel(id); load(); }
  async function retry(id: string) { try { await api.tasks.retry(id); } catch (e) {} load(); }

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Tasks</h2>
      {err && <p className="text-red-600">{err}</p>}
      <div className="flex gap-2">
        <input className="rounded border p-2" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Task title" />
        <input className="rounded border p-2" value={taskType} onChange={(e) => setTaskType(e.target.value)} placeholder="Task type" />
        <button className="rounded bg-slate-900 px-4 py-2 text-white" onClick={create}>Create</button>
      </div>
      <ul className="space-y-2">
        {items.map((t) => (
          <li key={t.id} className="rounded border bg-white p-3">
            <div className="flex items-center justify-between">
              <div>
                <div className="font-medium">{t.title} <span className="text-xs text-slate-500">({t.task_type})</span></div>
                <div className="text-sm text-slate-500">status: {t.status} {t.error_code ? `· ${t.error_code}` : ""}</div>
              </div>
              <div className="flex gap-2">
                {t.status !== "SUCCEEDED" && t.status !== "CANCELLED" && (
                  <button className="rounded border px-2 py-1 text-xs" onClick={() => cancel(t.id)}>Cancel</button>
                )}
                {(t.status === "FAILED" || t.status === "BLOCKED") && (
                  <button className="rounded border px-2 py-1 text-xs" onClick={() => retry(t.id)}>Retry</button>
                )}
              </div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}