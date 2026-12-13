"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function AuditPage() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.audit.list({ page_size: 50 }).then(setData).catch((e) => setErr(e.message));
  }, []);

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Audit Log</h2>
      {err && <p className="text-red-600">{err}</p>}
      <ul className="space-y-2">
        {(data?.items || []).map((a: any) => (
          <li key={a.id} className="rounded border bg-white p-3 text-sm">
            <div>{a.created_at} — {a.actor_type} {a.action}</div>
            <div className="text-slate-500">{a.resource_type} {a.resource_id} · {a.outcome}</div>
          </li>
        ))}
      </ul>
    </div>
  );
}