"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function NotificationsPage() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState("");

  async function load() {
    try { setData(await api.notifications.list({ page_size: 50 })); } catch (e: any) { setErr(e.message); }
  }
  useEffect(() => { load(); }, []);

  async function markAll() { await api.notifications.markAllRead(); load(); }

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Notifications</h2>
      {err && <p className="text-red-600">{err}</p>}
      <button className="rounded border px-3 py-2" onClick={markAll}>Mark all read</button>
      <ul className="space-y-2">
        {(data?.items || []).map((n: any) => (
          <li key={n.id} className={`rounded border bg-white p-3 ${n.read ? "opacity-60" : ""}`}>
            <div className="font-medium">{n.title}</div>
            <div className="text-sm text-slate-500">{n.message}</div>
            <div className="text-xs text-slate-400">{n.created_at} · {n.level}</div>
          </li>
        ))}
      </ul>
    </div>
  );
}