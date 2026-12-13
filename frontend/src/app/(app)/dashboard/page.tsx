"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function DashboardPage() {
  const [data, setData] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.dashboard().then(setData).catch((e) => setErr(e.message));
    api.health().then(setHealth).catch(() => {});
  }, []);

  if (err) return <p className="text-red-600">{err}</p>;
  if (!data) return <p>Loading...</p>;

  const cards = [
    ["Total projects", data.total_projects],
    ["Active projects", data.active_projects],
    ["Completed", data.completed_projects],
    ["Failed", data.failed_projects],
    ["Running tasks", data.running_tasks],
    ["Pending approvals", data.pending_approvals],
    ["Registered agents", data.registered_agents],
    ["Active agents", data.active_agents],
  ];

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">Boss Dashboard</h2>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {cards.map(([label, value]) => (
          <div key={String(label)} className="rounded border bg-white p-4 shadow-sm">
            <div className="text-sm text-slate-500">{label}</div>
            <div className="text-2xl font-bold">{value}</div>
          </div>
        ))}
      </div>
      {health && (
        <div className="rounded border bg-white p-4">
          <h3 className="font-semibold">System health</h3>
          <ul className="mt-2 space-y-1 text-sm">
            {health.components?.map((c: any) => (
              <li key={c.name}>{c.name}: {c.status} {c.detail ? `- ${c.detail}` : ""}</li>
            ))}
          </ul>
        </div>
      )}
      <div className="rounded border bg-white p-4">
        <h3 className="font-semibold">Recent activity</h3>
        <ul className="mt-2 space-y-1 text-sm">
          {data.recent_activity?.map((a: any) => (
            <li key={a.id}>{a.created_at} — {a.actor_type} {a.action} ({a.outcome})</li>
          ))}
        </ul>
      </div>
    </div>
  );
}