"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function SettingsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [key, setKey] = useState("feature_flag");
  const [value, setValue] = useState("{}");

  async function load() {
    try { setItems(await api.settings.list()); } catch (e: any) { setErr(e.message); }
  }
  useEffect(() => { load(); }, []);

  async function upsert() {
    let v = {};
    try { v = JSON.parse(value); } catch {}
    await api.settings.upsert({ key, value: v });
    load();
  }

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Settings</h2>
      {err && <p className="text-red-600">{err}</p>}
      <div className="flex gap-2">
        <input className="rounded border p-2" value={key} onChange={(e) => setKey(e.target.value)} placeholder="key" />
        <input className="rounded border p-2" value={value} onChange={(e) => setValue(e.target.value)} placeholder='{"a":1}' />
        <button className="rounded bg-slate-900 px-4 py-2 text-white" onClick={upsert}>Upsert</button>
      </div>
      <ul className="space-y-2">
        {items.map((s) => (
          <li key={s.id} className="rounded border bg-white p-3 text-sm">
            <div className="font-medium">{s.key}</div>
            <pre className="text-xs text-slate-500">{JSON.stringify(s.value)}</pre>
          </li>
        ))}
      </ul>
    </div>
  );
}