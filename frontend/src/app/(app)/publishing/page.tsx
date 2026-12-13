"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function PublishingPage() {
  const [dashboard, setDashboard] = useState<any>(null);
  const [accounts, setAccounts] = useState<any[]>([]);
  const [platforms, setPlatforms] = useState<any[]>([]);
  const [campaigns, setCampaigns] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [publications, setPublications] = useState<any[]>([]);
  const [schedules, setSchedules] = useState<any[]>([]);
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ asset_id: "", checksum: "", storage_reference: "", clearance_id: "", account_id: "", title: "", caption: "" });

  const load = async () => {
    try {
      setDashboard(await api.publishing.dashboard());
      setAccounts(await api.publishing.accounts());
      setPlatforms(await api.publishing.platforms());
      setCampaigns(await api.publishing.campaigns());
      setJobs(await api.publishing.jobs());
      setPublications(await api.publishing.publications());
      setSchedules(await api.publishing.schedules());
    } catch {
      setDashboard({ error: "Could not load publishing data" });
    }
  };
  useEffect(() => { load(); }, []);

  const act = async (fn: () => Promise<any>) => {
    setBusy(true);
    try { setResult(await fn()); await load(); }
    catch (e: any) { setResult({ error: String(e) }); }
    finally { setBusy(false); }
  };

  const createCampaign = async () => {
    const acct = accounts.find((a) => String(a.id) === form.account_id);
    if (!acct) return;
    await act(() => api.publishing.createCampaign({
      asset_id: form.asset_id, asset_version: 1, checksum: form.checksum,
      storage_reference: form.storage_reference, clearance_id: form.clearance_id,
      destinations: [{ platform: acct.platform, account_id: acct.id, mode: "PUBLISH_NOW",
                       metadata: { title: form.title, caption: form.caption, description: form.caption } }],
    }));
  };

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Publishing Center</h1>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {dashboard && Object.entries(dashboard).map(([k, v]) => (
          <div key={k} className="border rounded p-3">
            <p className="text-xs text-slate-500">{k.replaceAll("_", " ")}</p>
            <p className="text-xl font-semibold">{String(v)}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Platforms</h2>
          {platforms.map((p) => (
            <div key={p.platform} className="text-xs border-b py-1">
              <p className="font-medium">{p.name} · {p.capability}</p>
              <p>Credentials: {p.credentials_configured ? "configured" : "not configured"}</p>
              <p>Real upload tested: {p.real_upload_tested ? "yes" : "no"}</p>
            </div>
          ))}
        </div>

        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Accounts</h2>
          {accounts.length === 0 ? <p className="text-sm text-slate-500">No connected accounts.</p> : accounts.map((a) => (
            <div key={a.id} className="text-xs border-b py-1">
              <p className="font-medium">{a.platform} · {a.platform_account_id}</p>
              <p>{a.connection_status} · {a.capability_status}</p>
              <button className="border rounded px-2 py-1 mt-1" disabled={busy} onClick={() => act(() => api.publishing.disconnect(a.id))}>Disconnect</button>
            </div>
          ))}
          <p className="text-xs text-slate-500 mt-2">OAuth connection needs platform client credentials and an authorized account.</p>
        </div>

        <div className="border rounded p-3 space-y-2">
          <h2 className="font-semibold">New Campaign</h2>
          <input className="border rounded px-2 py-1 w-full" placeholder="Asset ID" value={form.asset_id} onChange={(e) => setForm({ ...form, asset_id: e.target.value })} />
          <input className="border rounded px-2 py-1 w-full" placeholder="SHA-256" value={form.checksum} onChange={(e) => setForm({ ...form, checksum: e.target.value })} />
          <input className="border rounded px-2 py-1 w-full" placeholder="Storage reference" value={form.storage_reference} onChange={(e) => setForm({ ...form, storage_reference: e.target.value })} />
          <input className="border rounded px-2 py-1 w-full" placeholder="Clearance ID" value={form.clearance_id} onChange={(e) => setForm({ ...form, clearance_id: e.target.value })} />
          <select className="border rounded px-2 py-1 w-full" value={form.account_id} onChange={(e) => setForm({ ...form, account_id: e.target.value })}>
            <option value="">Select account</option>
            {accounts.map((a) => <option key={a.id} value={a.id}>{a.platform} · {a.platform_account_id}</option>)}
          </select>
          <input className="border rounded px-2 py-1 w-full" placeholder="Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <textarea className="border rounded px-2 py-1 w-full h-20" placeholder="Caption / description" value={form.caption} onChange={(e) => setForm({ ...form, caption: e.target.value })} />
          <button className="border rounded px-3 py-1" disabled={busy || !form.asset_id || !form.checksum || !form.account_id} onClick={createCampaign}>Create campaign</button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Campaigns</h2>
          {campaigns.map((c) => (
            <div key={c.id} className="text-sm border-b py-2">
              <p className="font-medium">{c.name || c.asset_id} · {c.status}</p>
              {c.jobs.map((j: any) => (
                <p key={j.id} className="text-xs">{j.platform}: {j.state} {j.publication_url || ""} {j.error_code || ""}</p>
              ))}
              <div className="flex gap-2 mt-1">
                <button className="border rounded px-2 py-1 text-xs" disabled={busy} onClick={() => act(() => api.publishing.approveCampaign(c.id))}>Approve</button>
                <button className="border rounded px-2 py-1 text-xs" disabled={busy} onClick={() => act(() => api.publishing.submitCampaign(c.id))}>Submit</button>
              </div>
            </div>
          ))}
          {campaigns.length === 0 && <p className="text-sm text-slate-500">No campaigns.</p>}
        </div>

        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Jobs</h2>
          <div className="max-h-72 overflow-auto">
            {jobs.map((j) => (
              <div key={j.id} className="text-sm border-b py-1">
                <p className="font-medium">{j.platform} · {j.state}</p>
                <p className="text-xs">{j.publication_id || "no publication id"} · retries {j.retry_count}</p>
                <p className="text-xs text-slate-500">{j.error || ""}</p>
                <div className="flex gap-1 mt-1">
                  <button className="border rounded px-2 py-1 text-xs" disabled={busy} onClick={() => act(() => api.publishing.verify(j.id))}>Verify</button>
                  <button className="border rounded px-2 py-1 text-xs" disabled={busy} onClick={() => act(() => api.publishing.retry(j.id))}>Retry</button>
                  <button className="border rounded px-2 py-1 text-xs" disabled={busy} onClick={() => act(() => api.publishing.cancel(j.id))}>Cancel</button>
                </div>
              </div>
            ))}
            {jobs.length === 0 && <p className="text-sm text-slate-500">No jobs.</p>}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Schedules</h2>
          {schedules.map((s) => <p key={s.id} className="text-xs">{s.scheduled_for} · {s.timezone} · {s.status}</p>)}
          <button className="border rounded px-2 py-1 text-xs mt-2" disabled={busy} onClick={() => act(() => api.publishing.runScheduler())}>Run due schedules</button>
        </div>
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Verified Publications</h2>
          {publications.map((p) => (
            <p key={p.id} className="text-xs">{p.platform}: {p.publication_id} · {p.verified ? "verified" : "unverified"}</p>
          ))}
          {publications.length === 0 && <p className="text-sm text-slate-500">No confirmed publications.</p>}
        </div>
      </div>

      {result && <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto max-h-72">{JSON.stringify(result, null, 2)}</pre>}
    </div>
  );
}
