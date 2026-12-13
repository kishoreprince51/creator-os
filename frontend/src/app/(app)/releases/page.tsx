"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function ReleasesPage() {
  const [dashboard, setDashboard] = useState<any>(null);
  const [runs, setRuns] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [destinations, setDestinations] = useState<any[]>([]);
  const [policies, setPolicies] = useState<any[]>([]);
  const [audit, setAudit] = useState<any[]>([]);
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ asset_id: "", checksum: "", destination: "youtube", account: "" });

  const load = async () => {
    try {
      setDashboard(await api.releases.dashboard());
      setRuns(await api.releases.list());
      setDestinations(await api.releases.destinations());
      setPolicies(await api.releases.policies());
      setAudit(await api.releases.audit());
    } catch {
      setDashboard({ error: "Could not load release data" });
    }
  };
  useEffect(() => { load(); }, []);

  const evaluate = async () => {
    setBusy(true);
    try {
      const r = await api.releases.evaluate({
        asset_id: form.asset_id, checksum: form.checksum, destination: form.destination,
        destination_account_id: form.account, disclosure: { ai_generated: false },
      });
      setSelected(r);
      await load();
    } catch (e: any) { setResult({ error: String(e) }); }
    finally { setBusy(false); }
  };

  const act = async (fn: () => Promise<any>) => {
    setBusy(true);
    try { setResult(await fn()); if (selected) setSelected(await api.releases.get(selected.id)); }
    finally { setBusy(false); }
  };

  const auth = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      setResult(await api.releases.authorize({
        asset_id: selected.asset_id, asset_version: selected.asset_version,
        checksum: selected.checksum, destination: selected.destination,
        destination_account_id: selected.account,
      }));
    } finally { setBusy(false); }
  };

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Release Readiness Center</h1>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {dashboard && Object.entries(dashboard).map(([k, v]) => (
          <div key={k} className="border rounded p-3">
            <p className="text-xs text-slate-500">{k.replaceAll("_", " ")}</p>
            <p className="text-xl font-semibold">{String(v)}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="border rounded p-3 space-y-2">
          <h2 className="font-semibold">Evaluate Release</h2>
          <input className="border rounded px-2 py-1 w-full" placeholder="Asset ID" value={form.asset_id} onChange={(e) => setForm({ ...form, asset_id: e.target.value })} />
          <input className="border rounded px-2 py-1 w-full" placeholder="SHA-256 checksum" value={form.checksum} onChange={(e) => setForm({ ...form, checksum: e.target.value })} />
          <input className="border rounded px-2 py-1 w-full" placeholder="Destination account ID" value={form.account} onChange={(e) => setForm({ ...form, account: e.target.value })} />
          <select className="border rounded px-2 py-1 w-full" value={form.destination} onChange={(e) => setForm({ ...form, destination: e.target.value })}>
            {["youtube", "instagram", "tiktok"].map((p) => <option key={p}>{p}</option>)}
          </select>
          <button className="border rounded px-3 py-1" disabled={busy || !form.asset_id || !form.checksum || !form.account} onClick={evaluate}>Evaluate</button>
        </div>

        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Clearances</h2>
          <div className="max-h-64 overflow-auto space-y-1">
            {runs.map((r) => (
              <button key={r.id} className="w-full text-left text-sm border-b py-1" onClick={async () => setSelected(await api.releases.get(r.id))}>
                {r.asset_id} · {r.destination} · {r.decision}
              </button>
            ))}
            {runs.length === 0 && <p className="text-sm text-slate-500">No clearances yet.</p>}
          </div>
        </div>

        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Destinations</h2>
          {destinations.length === 0 ? <p className="text-sm text-slate-500">No accounts registered.</p> : destinations.map((d) => (
            <div key={`${d.platform}-${d.account_id}`} className="text-xs border-b py-1">
              <p className="font-medium">{d.platform} · {d.account_id}</p>
              <p>Auth: {d.authorization_status} · API: {d.api_access_status}</p>
            </div>
          ))}
          <h3 className="font-semibold mt-3 mb-1">Policies</h3>
          {policies.map((p) => <p key={p.id} className="text-xs">{p.platform}: {p.status} ({p.retrieval_status})</p>)}
        </div>
      </div>

      {selected && (
        <div className="border rounded p-3 space-y-2">
          <h2 className="font-semibold">Clearance Inspector</h2>
          <p className="text-sm">Decision: <strong>{selected.decision}</strong> · Asset {selected.asset_id} v{selected.asset_version} · {selected.destination}</p>
          <p className="text-xs">Checksum: {selected.checksum}</p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {selected.items.map((i: any) => (
              <div key={i.check} className="border-l-4 border-slate-300 pl-2 text-sm">
                <p className="font-medium">{i.check}: {i.status}</p>
                <p className="text-xs text-slate-500">{i.detail?.reason}</p>
              </div>
            ))}
          </div>
          <div className="flex flex-wrap gap-2">
            <button className="border rounded px-2 py-1" disabled={busy} onClick={() => act(() => api.releases.approve(selected.id, { explanation: "Approved in dashboard." }))}>Approve</button>
            <button className="border rounded px-2 py-1" disabled={busy} onClick={() => act(() => api.releases.reject(selected.id, { reason: "Rejected in dashboard." }))}>Reject</button>
            <button className="border rounded px-2 py-1" disabled={busy} onClick={() => act(() => api.releases.revalidate(selected.id))}>Revalidate</button>
            <button className="border rounded px-2 py-1" disabled={busy} onClick={() => act(() => api.releases.revoke(selected.id, { reason: "Revoked in dashboard." }))}>Revoke</button>
            <button className="border rounded px-2 py-1" disabled={busy} onClick={() => act(() => api.releases.evidence(selected.id))}>Evidence package</button>
            <button className="border rounded px-2 py-1" disabled={busy} onClick={auth}>Check authorization</button>
          </div>
          {result && <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto max-h-64">{JSON.stringify(result, null, 2)}</pre>}
        </div>
      )}

      <div className="border rounded p-3">
        <h2 className="font-semibold mb-2">Release Audit</h2>
        <div className="max-h-48 overflow-auto text-xs space-y-1">
          {audit.map((a) => <p key={a.id}>{a.created_at} · {a.event} · {a.actor}</p>)}
        </div>
      </div>
    </div>
  );
}
