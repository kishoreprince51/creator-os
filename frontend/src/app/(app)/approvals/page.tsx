"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function ApprovalsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [err, setErr] = useState("");

  async function load() {
    try {
      const r = await api.approvals.list();
      setItems(r.items || []);
    } catch (e: any) { setErr(e.message); }
  }
  useEffect(() => { load(); }, []);

  async function approve(id: string) { await api.approvals.approve(id); load(); }
  async function reject(id: string) { await api.approvals.reject(id); load(); }

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Approvals</h2>
      {err && <p className="text-red-600">{err}</p>}
      <ul className="space-y-2">
        {items.map((a) => (
          <li key={a.id} className="rounded border bg-white p-3">
            <div className="font-medium">{a.approval_type} — {a.status}</div>
            <div className="text-sm text-slate-500">task: {a.task_id || "—"}</div>
            {a.status === "PENDING" && (
              <div className="mt-2 flex gap-2">
                <button className="rounded bg-green-600 px-3 py-1 text-xs text-white" onClick={() => approve(a.id)}>Approve</button>
                <button className="rounded bg-red-600 px-3 py-1 text-xs text-white" onClick={() => reject(a.id)}>Reject</button>
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}