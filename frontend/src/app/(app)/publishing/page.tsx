"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import {
  Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, Progress, Stat, StatusChip, Tabs, timeAgo,
} from "@/components/ui";
import { IconAlert, IconCheck, IconRefresh, IconSend } from "@/components/icons";

type Tab = "campaigns" | "jobs" | "schedule";

export default function PublishingPage() {
  const [dashboard, setDashboard] = useState<any>(null);
  const [accounts, setAccounts] = useState<any[]>([]);
  const [platforms, setPlatforms] = useState<any[]>([]);
  const [campaigns, setCampaigns] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [publications, setPublications] = useState<any[]>([]);
  const [schedules, setSchedules] = useState<any[]>([]);
  const [media, setMedia] = useState<any[]>([]);
  const [tab, setTab] = useState<Tab>("campaigns");
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ asset_id: "", checksum: "", storage_reference: "", clearance_id: "", account_id: "", title: "", caption: "" });

  const load = useCallback(async () => {
    setError("");
    try {
      const [d, a, p, c, j, pub, s, m] = await Promise.all([
        api.publishing.dashboard(), api.publishing.accounts(), api.publishing.platforms(),
        api.publishing.campaigns(), api.publishing.jobs(), api.publishing.publications(),
        api.publishing.schedules(), api.media.list(),
      ]);
      setDashboard(d); setAccounts(a); setPlatforms(p); setCampaigns(c); setJobs(j);
      setPublications(pub); setSchedules(s); setMedia(m);
    } catch (e: any) { setError(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const act = async (fn: () => Promise<any>) => {
    setBusy(true); setResult(null); setError("");
    try { setResult(await fn()); await load(); }
    catch (e: any) { setError(String(e?.message || e)); }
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

  function pickAsset(id: string) {
    const m = media.find((x) => x.id === id);
    setForm({
      ...form, asset_id: id,
      checksum: m?.checksum || m?.sha256 || form.checksum,
      storage_reference: m?.storage_key || m?.storage_reference || form.storage_reference,
    });
  }

  if (loading) return <Loading label="Loading publishing" />;

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Publishing jobs" subtitle="Campaigns and per-platform jobs. A post is published only when a platform result is stored.">
        <button className="btn btn-sm" type="button" onClick={() => void load()}><IconRefresh className="h-3.5 w-3.5" /> Refresh</button>
        <Link href="/control/accounts" className="btn btn-sm">Social accounts</Link>
        <Link href="/control/calendar" className="btn btn-primary btn-sm">Calendar</Link>
      </PageHeader>

      {error && <ErrorNote message={error} onRetry={() => void load()} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Published" value={dashboard?.published ?? 0} tone="ok" hint="confirmed results" />
        <Stat label="Scheduled" value={dashboard?.scheduled ?? 0} hint={`${schedules.length} schedule record(s)`} />
        <Stat label="Failed" value={dashboard?.failed ?? 0} tone={dashboard?.failed ? "danger" : "default"} hint={`${jobs.filter((j) => j.state === "FAILED").length} job(s)`} />
        <Stat label="Blocked" value={dashboard?.blocked ?? 0} tone={dashboard?.blocked ? "warn" : "default"} hint="gate stopped the upload" />
      </div>

      {result && (
        <div className="rounded-xl border px-4 py-3 text-[11.5px]" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}>
          <div className="mb-1 flex items-center gap-2 font-medium"><IconCheck className="h-3.5 w-3.5" style={{ color: "var(--ok)" }} /> Last response</div>
          <pre className="max-h-40 overflow-auto text-[10.5px]" style={{ color: "var(--text-muted)" }}>{JSON.stringify(result, null, 2)}</pre>
        </div>
      )}

      <Tabs value={tab} onChange={setTab} tabs={[
        { key: "campaigns", label: "Campaigns", count: campaigns.length },
        { key: "jobs", label: "Jobs", count: jobs.length },
        { key: "schedule", label: "Schedule and results", count: schedules.length },
      ]} />

      {tab === "campaigns" && (
        <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
          <Card>
            <CardHeader title="Campaigns" subtitle="A campaign holds one job per platform" />
            {campaigns.length === 0 ? <Empty title="No campaigns" hint="Create a campaign with an approved asset and a connected account." /> : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {campaigns.map((c) => (
                  <li key={c.id} className="px-4 py-3.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[12.5px] font-medium">{c.name || c.asset_id}</span>
                      <StatusChip status={c.status} />
                    </div>
                    <div className="mt-2 space-y-1.5">
                      {(c.jobs || []).map((j: any) => (
                        <div key={j.id} className="flex flex-wrap items-center gap-2 rounded-lg px-2.5 py-1.5 text-[11px]" style={{ background: "var(--surface-2)" }}>
                          <span className="font-medium">{j.platform}</span>
                          <StatusChip status={j.state} />
                          {j.publication_url && <a href={j.publication_url} target="_blank" rel="noreferrer" className="chip hover:underline">open post</a>}
                          {j.error_code && <span style={{ color: "var(--danger)" }}>{j.error_code}</span>}
                        </div>
                      ))}
                    </div>
                    <div className="mt-2 flex gap-2">
                      <button className="btn btn-sm" type="button" disabled={busy} onClick={() => void act(() => api.publishing.approveCampaign(c.id))}>Approve</button>
                      <button className="btn btn-primary btn-sm" type="button" disabled={busy} onClick={() => void act(() => api.publishing.submitCampaign(c.id))}>
                        <IconSend className="h-3.5 w-3.5" /> Submit
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <CardHeader title="New campaign" subtitle="Requires asset checksum and clearance" />
            <div className="space-y-2 p-4">
              <select className="select w-full" value={form.asset_id} onChange={(e) => pickAsset(e.target.value)} aria-label="Select asset">
                <option value="">Select media asset</option>
                {media.map((m) => <option key={m.id} value={m.id}>{m.filename}</option>)}
              </select>
              <input className="input w-full" placeholder="Asset ID" value={form.asset_id} onChange={(e) => setForm({ ...form, asset_id: e.target.value })} aria-label="Asset ID" />
              <input className="input w-full" placeholder="SHA-256 checksum" value={form.checksum} onChange={(e) => setForm({ ...form, checksum: e.target.value })} aria-label="Checksum" />
              <input className="input w-full" placeholder="Storage reference" value={form.storage_reference} onChange={(e) => setForm({ ...form, storage_reference: e.target.value })} aria-label="Storage reference" />
              <input className="input w-full" placeholder="Clearance ID" value={form.clearance_id} onChange={(e) => setForm({ ...form, clearance_id: e.target.value })} aria-label="Clearance ID" />
              <select className="select w-full" value={form.account_id} onChange={(e) => setForm({ ...form, account_id: e.target.value })} aria-label="Select account">
                <option value="">Select connected account</option>
                {accounts.filter((a) => a.connection_status === "CONNECTED").map((a) => <option key={a.id} value={a.id}>{a.platform} · {a.display_name || a.platform_account_id}</option>)}
              </select>
              <input className="input w-full" placeholder="Post title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} aria-label="Post title" />
              <textarea className="input min-h-[84px] w-full" placeholder="Caption or description" value={form.caption} onChange={(e) => setForm({ ...form, caption: e.target.value })} aria-label="Caption" />
              {accounts.length === 0 && (
                <div className="flex items-start gap-2 rounded-lg px-3 py-2 text-[11px]" style={{ background: "var(--warn-soft)", color: "var(--warn)" }}>
                  <IconAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" /> No account is connected. <Link href="/control/accounts" className="underline">Connect one first.</Link>
                </div>
              )}
              <button className="btn btn-primary w-full" type="button" disabled={busy || !form.asset_id || !form.checksum || !form.account_id} onClick={() => void createCampaign()}>
                {busy ? "Working…" : "Create campaign"}
              </button>
              <p className="text-[10.5px] faint">Publishing also needs a Boss approval, release clearance and a passing moderation gate. These gates fail closed.</p>
            </div>
          </Card>
        </div>
      )}

      {tab === "jobs" && (
        <Card>
          <CardHeader title="Platform jobs" subtitle="Retry, verify or cancel each job" />
          {jobs.length === 0 ? <Empty title="No jobs yet" hint="Jobs appear when a campaign is submitted." /> : (
            <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
              {jobs.map((j) => (
                <li key={j.id} className="px-4 py-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-[12.5px] font-medium">{j.platform}</span>
                      <StatusChip status={j.state} />
                      <span className="chip">retries {j.retry_count}</span>
                    </div>
                    <div className="flex gap-1.5">
                      <button className="btn btn-sm" type="button" disabled={busy} onClick={() => void act(() => api.publishing.verify(j.id))}>Verify</button>
                      <button className="btn btn-sm" type="button" disabled={busy} onClick={() => void act(() => api.publishing.retry(j.id))}>Retry</button>
                      <button className="btn btn-sm" type="button" disabled={busy} onClick={() => void act(() => api.publishing.cancel(j.id))}>Cancel</button>
                    </div>
                  </div>
                  <div className="mt-1.5 text-[11px] faint">{j.publication_id || "no publication id"} · {j.error || "no error"}</div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      {tab === "schedule" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader title="Schedules" subtitle="Run due schedules to submit them" action={
              <button className="btn btn-sm" type="button" disabled={busy} onClick={() => void act(() => api.publishing.runScheduler())}>Run due</button>
            } />
            {schedules.length === 0 ? <Empty title="No schedules" hint="A schedule posts at the planned time." /> : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {schedules.map((s) => (
                  <li key={s.id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-[12px]">
                    <div>
                      <div className="font-medium">{new Date(s.scheduled_for).toLocaleString()}</div>
                      <div className="text-[10.5px] faint">{s.timezone} · {timeAgo(s.scheduled_for)}</div>
                    </div>
                    <StatusChip status={s.status} />
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <CardHeader title="Verified publications" subtitle="Only stored platform results appear" />
            {publications.length === 0 ? <Empty title="No confirmed publications" hint="Nothing is marked published without a stored result." /> : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {publications.map((p) => (
                  <li key={p.id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-[12px]">
                    <div className="min-w-0">
                      <div className="truncate font-medium">{p.platform} · {p.publication_id}</div>
                      <div className="text-[10.5px] faint">{p.verified ? "verified" : "unverified"}</div>
                    </div>
                    <StatusChip status={p.verified ? "SUCCEEDED" : "PENDING"} />
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card className="lg:col-span-2">
            <CardHeader title="Platform capability" subtitle="What each platform can do in this build" action={<Link className="btn btn-sm" href="/control/accounts">Manage accounts</Link>} />
            <div className="grid gap-2 p-4 sm:grid-cols-4">
              {platforms.map((p) => (
                <div key={p.platform} className="rounded-xl border px-3 py-2.5 text-[11.5px]" style={{ borderColor: "var(--border)" }}>
                  <div className="font-medium">{p.name}</div>
                  <div className="mt-1 faint">{p.capability}</div>
                  <div className="mt-1 flex flex-wrap gap-1">
                    <span className={`chip ${p.credentials_configured ? "chip-ok" : "chip-warn"}`}>{p.credentials_configured ? "configured" : "no credentials"}</span>
                    <span className="chip">{p.real_upload_tested ? "upload tested" : "not tested"}</span>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
