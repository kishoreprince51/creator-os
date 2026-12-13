"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function BudgetPage() {
  const [policies, setPolicies] = useState<any[]>([]);
  const [costs, setCosts] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [name, setName] = useState("Default policy");

  async function load() {
    try {
      setPolicies(await api.budget.policies());
      setCosts(await api.budget.costs());
    } catch (e: any) { setErr(e.message); }
  }
  useEffect(() => { load(); }, []);

  async function createPolicy() {
    await api.budget.createPolicy({ name, monthly_limit_cents: 100000 });
    load();
  }

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Budget & Costs</h2>
      {err && <p className="text-red-600">{err}</p>}
      <div className="flex gap-2">
        <input className="rounded border p-2" value={name} onChange={(e) => setName(e.target.value)} />
        <button className="rounded bg-slate-900 px-4 py-2 text-white" onClick={createPolicy}>Create policy</button>
      </div>
      <div className="rounded border bg-white p-3">
        <h3 className="font-semibold">Policies</h3>
        <ul className="mt-2 space-y-1 text-sm">
          {policies.map((p) => <li key={p.id}>{p.name} — monthly {p.monthly_limit_cents} cents</li>)}
        </ul>
      </div>
      <div className="rounded border bg-white p-3">
        <h3 className="font-semibold">Costs</h3>
        <ul className="mt-2 space-y-1 text-sm">
          {costs.map((c) => <li key={c.id}>{c.category} — {c.amount_cents} {c.currency}</li>)}
        </ul>
      </div>
    </div>
  );
}