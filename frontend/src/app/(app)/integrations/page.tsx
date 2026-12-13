"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function IntegrationsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [provider, setProvider] = useState("youtube");
  const [name, setName] = useState("My integration");

  async function load() {
    try { setItems(await api.integrations.list()); } catch (e: any) { setErr(e.message); }
  }
  useEffect(() => { load(); }, []);

  async function create() {
    await api.integrations.create({ provider, name, config: {} });
    load();
  }

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Integrations</h2>
      {err && <p className="text-red-600">{err}</p>}
      <div className="flex gap-2">
        <input className="rounded border p-2" value={provider} onChange={(e) => setProvider(e.target.value)} placeholder="provider" />
        <input className="rounded border p-2" value={name} onChange={(e) => setName(e.target.value)} placeholder="name" />
        <button className="rounded bg-slate-900 px-4 py-2 text-white" onClick={create}>Add</button>
      </div>
      <ul className="space-y-2">
        {items.map((i) => (
          <li key={i.id} className="rounded border bg-white p-3">
            <div className="font-medium">{i.name} <span className="text-xs text-slate-500">({i.provider})</span></div>
            <div className="text-sm text-slate-500">status: {i.status} · enabled: {String(i.enabled)}</div>
            <div className="mt-2 flex gap-2">
              <button className="rounded border px-2 py-1 text-xs" onClick={async () => { await api.integrations.enable(i.id); load(); }}>Enable</button>
              <button className="rounded border px-2 py-1 text-xs" onClick={async () => { await api.integrations.disable(i.id); load(); }}>Disable</button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}