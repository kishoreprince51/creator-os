"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function AgentsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [err, setErr] = useState("");

  async function load() {
    try { setItems(await api.agents.list()); } catch (e: any) { setErr(e.message); }
  }
  useEffect(() => { load(); }, []);

  async function toggle(a: any) {
    if (a.status === "ACTIVE") await api.agents.deactivate(a.id); else await api.agents.activate(a.id);
    load();
  }

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Agents</h2>
      {err && <p className="text-red-600">{err}</p>}
      <div className="flex gap-2">
        <button className="rounded border px-3 py-2" onClick={async () => { await api.agents.pauseAll(); load(); }}>Pause all</button>
        <button className="rounded border px-3 py-2" onClick={async () => { await api.agents.resumeAll(); load(); }}>Resume all</button>
      </div>
      <ul className="space-y-2">
        {items.map((a) => (
          <li key={a.id} className="rounded border bg-white p-3">
            <div className="flex items-center justify-between">
              <div>
                <div className="font-medium">{a.name} <span className="text-xs text-slate-500">({a.agent_key})</span></div>
                <div className="text-sm text-slate-500">status: {a.status} · health: {a.health_status}</div>
                <div className="text-xs text-slate-400">{a.capabilities?.join(", ")}</div>
              </div>
              <button className="rounded border px-3 py-1 text-sm" onClick={() => toggle(a)}>
                {a.status === "ACTIVE" ? "Deactivate" : "Activate"}
              </button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}