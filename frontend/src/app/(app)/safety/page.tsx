"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function SafetyPage() {
  const [dashboard, setDashboard] = useState<any>(null);
  const [runs, setRuns] = useState<any[]>([]);
  const [audit, setAudit] = useState<any[]>([]);
  const [platforms, setPlatforms] = useState<any[]>([]);
  const [policy, setPolicy] = useState<any>(null);
  const [selected, setSelected] = useState<any>(null);
  const [text, setText] = useState("");
  const [assetId, setAssetId] = useState("");
  const [stage, setStage] = useState("SCRIPT");
  const [gateResult, setGateResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    try {
      setDashboard(await api.moderation.dashboard());
      setRuns(await api.moderation.runs());
      setAudit(await api.moderation.audit());
      setPlatforms(await api.moderation.platformPolicies());
      setPolicy(await api.moderation.policies());
    } catch {
      setDashboard({ error: "Could not load moderation data" });
    }
  };
  useEffect(() => { load(); }, []);

  const analyze = async () => {
    setBusy(true);
    try {
      const r = await api.moderation.analyzeText({ project_id: "dashboard", asset_id: assetId, stage, texts: [text] });
      setSelected(await api.moderation.run(r.run_id));
      await load();
    } finally { setBusy(false); }
  };

  const review = async (action: string) => {
    if (!selected) return;
    setBusy(true);
    try {
      await api.moderation.review({ run_id: selected.id, action, justification: `Dashboard action: ${action}` });
      setSelected(await api.moderation.run(selected.id));
      await load();
    } finally { setBusy(false); }
  };

  const checkGate = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      setGateResult(await api.moderation.gate({ project_id: "dashboard", asset_id: selected.asset_id, checksum: selected.checksum, destination: "youtube" }));
    } finally { setBusy(false); }
  };

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Content Safety Center</h1>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {dashboard && Object.entries(dashboard).map(([k, v]) => (
          <div key={k} className="border rounded p-3">
            <p className="text-xs text-slate-500">{k.replaceAll("_", " ")}</p>
            <p className="text-xl font-semibold">{String(v)}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="border rounded p-3 space-y-2">
          <h2 className="font-semibold">Analyze Text</h2>
          <input className="border rounded px-2 py-1 w-full" placeholder="Asset ID" value={assetId} onChange={(e) => setAssetId(e.target.value)} />
          <select className="border rounded px-2 py-1 w-full" value={stage} onChange={(e) => setStage(e.target.value)}>
            {["RESEARCH", "SCRIPT", "STORYBOARD", "GENERATED_ASSET", "TIMELINE", "FINAL_RENDER", "PRE_PUBLISH"].map((s) => <option key={s}>{s}</option>)}
          </select>
          <textarea className="border rounded px-2 py-1 w-full h-24" placeholder="Script, caption or transcript" value={text} onChange={(e) => setText(e.target.value)} />
          <button className="border rounded px-3 py-1" disabled={busy || !text} onClick={analyze}>Run moderation</button>
        </div>

        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Policy</h2>
          {policy ? (
            <div className="text-sm space-y-1">
              <p>{policy.policy.name} v{policy.policy.version} ({policy.policy.status})</p>
              <p className="text-xs text-slate-500">{policy.categories.length} categories, {policy.rules.length} rules</p>
              <p className="text-xs">Hard-block categories: {policy.categories.filter((c: any) => c.hard_block === "true").map((c: any) => c.key).join(", ")}</p>
            </div>
          ) : <p className="text-sm text-slate-500">Loading...</p>}
          <h3 className="font-semibold mt-3 mb-1">Platform Sources</h3>
          {platforms.map((p) => (
            <p key={p.id} className="text-xs">{p.platform}: {p.status} ({p.retrieval_status})</p>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Moderation Runs</h2>
          <div className="max-h-72 overflow-auto space-y-1">
            {runs.map((r) => (
              <button key={r.id} className="w-full text-left text-sm border-b py-1" onClick={async () => setSelected(await api.moderation.run(r.id))}>
                <span className="font-medium">{r.asset_id || "no asset"}</span> · {r.stage} · {r.decision} · {r.severity}
              </button>
            ))}
            {runs.length === 0 && <p className="text-sm text-slate-500">No runs yet.</p>}
          </div>
        </div>

        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Selected Run</h2>
          {!selected ? <p className="text-sm text-slate-500">Select a run.</p> : (
            <div className="space-y-2 text-sm">
              <p>Decision: <strong>{selected.decision}</strong> · Severity: {selected.severity} · Status: {selected.status}</p>
              <p className="text-xs">Policy {selected.policy_version} · {selected.provider} / {selected.model_version}</p>
              {selected.findings.map((f: any) => (
                <div key={f.id} className="border-l-4 border-amber-400 pl-2">
                  <p className="font-medium">{f.category} · {f.severity} · confidence {f.confidence}</p>
                  <p className="text-xs">{f.explanation}</p>
                  <p className="text-xs text-slate-500">Evidence: {f.evidence} · Rule: {f.rule}</p>
                </div>
              ))}
              <div className="flex flex-wrap gap-2 pt-1">
                <button className="border rounded px-2 py-1" disabled={busy} onClick={() => review("approve")}>Approve</button>
                <button className="border rounded px-2 py-1" disabled={busy} onClick={() => review("reject")}>Reject</button>
                <button className="border rounded px-2 py-1" disabled={busy} onClick={() => review("false_positive")}>False positive</button>
                <button className="border rounded px-2 py-1" disabled={busy} onClick={() => review("request_modification")}>Request change</button>
                <button className="border rounded px-2 py-1" disabled={busy} onClick={checkGate}>Check publish gate</button>
              </div>
              {gateResult && (
                <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(gateResult, null, 2)}</pre>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="border rounded p-3">
        <h2 className="font-semibold mb-2">Audit</h2>
        <div className="max-h-64 overflow-auto text-xs space-y-1">
          {audit.map((a) => (
            <p key={a.id}>{a.created_at} · {a.event_type} · {a.actor}</p>
          ))}
        </div>
      </div>
    </div>
  );
}
