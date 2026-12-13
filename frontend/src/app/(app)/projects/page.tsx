"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function ProjectsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [name, setName] = useState("");
  const [err, setErr] = useState("");

  async function load() {
    try {
      const r = await api.projects.list();
      setItems(r.items || []);
    } catch (e: any) { setErr(e.message); }
  }
  useEffect(() => { load(); }, []);

  async function create() {
    if (!name) return;
    await api.projects.create({ name, platform_targets: [] });
    setName("");
    load();
  }

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Projects</h2>
      {err && <p className="text-red-600">{err}</p>}
      <div className="flex gap-2">
        <input className="rounded border p-2" value={name} onChange={(e) => setName(e.target.value)} placeholder="New project name" />
        <button className="rounded bg-slate-900 px-4 py-2 text-white" onClick={create}>Create</button>
      </div>
      <ul className="space-y-2">
        {items.map((p) => (
          <li key={p.id} className="rounded border bg-white p-3">
            <div className="font-medium">{p.name}</div>
            <div className="text-sm text-slate-500">status: {p.status}</div>
          </li>
        ))}
      </ul>
    </div>
  );
}