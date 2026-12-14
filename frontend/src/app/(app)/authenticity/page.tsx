"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function AuthenticityPage() {
  const [caps, setCaps] = useState<any>(null);
  const [signers, setSigners] = useState<any[]>([]);
  const [assetId, setAssetId] = useState("");
  const [ref, setRef] = useState("");
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    try {
      setCaps(await api.provenance.capabilities());
      setSigners(await api.provenance.signers());
    } catch {
      setCaps({ available: false });
    }
  };
  useEffect(() => { load(); }, []);

  const run = async (fn: () => Promise<any>) => {
    setBusy(true);
    try { setResult(await fn()); } catch (e: any) { setResult({ error: String(e) }); }
    setBusy(false);
  };

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Content Authenticity Center</h1>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">C2PA Capabilities</h2>
          {!caps ? <p className="text-sm text-slate-500">Loading...</p> : (
            <div className="text-sm space-y-1">
              <p>SDK available: {caps.available ? "YES" : "NO"}</p>
              <p>SDK: {caps.sdk || "NOT_CONFIGURED"} {caps.version ? (typeof caps.version === "object" ? JSON.stringify(caps.version) : caps.version) : ""}</p>
              <p>Formats: {(caps.supported_formats || []).join(", ") || "none reported"}</p>
            </div>
          )}
        </div>
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Signers</h2>
          {signers.length === 0 ? <p className="text-sm text-slate-500">No signer.</p> : signers.map((s) => (
            <div key={s.id} className="text-sm border-b py-1">
              <p className="font-medium">{s.name}</p>
              <p>Environment: {s.environment} | Status: {s.status}</p>
              <p className="text-xs break-all">Fingerprint: {s.fingerprint}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="border rounded p-3 space-y-2">
        <h2 className="font-semibold">Asset Integrity and C2PA</h2>
        <div className="flex flex-col md:flex-row gap-2">
          <input className="border rounded px-2 py-1 flex-1" placeholder="Asset ID" value={assetId} onChange={(e) => setAssetId(e.target.value)} />
          <input className="border rounded px-2 py-1 flex-1" placeholder="Storage reference (path in media storage)" value={ref} onChange={(e) => setRef(e.target.value)} />
        </div>
        <div className="flex flex-wrap gap-2">
          <button className="border rounded px-3 py-1" disabled={busy || !assetId || !ref} onClick={() => run(() => api.provenance.hash(assetId, ref))}>Hash</button>
          <button className="border rounded px-3 py-1" disabled={busy || !assetId || !ref} onClick={() => run(() => api.provenance.verifyHash(assetId, ref))}>Verify hash</button>
          <button className="border rounded px-3 py-1" disabled={busy || !assetId || !ref} onClick={() => run(() => api.provenance.inspect(assetId, ref))}>Inspect manifest</button>
          <button className="border rounded px-3 py-1" disabled={busy || !assetId || !ref} onClick={() => run(() => api.provenance.sign(assetId, ref))}>Sign</button>
          <button className="border rounded px-3 py-1" disabled={busy || !assetId || !ref} onClick={() => run(() => api.provenance.verify(assetId, ref))}>Verify signed asset</button>
          <button className="border rounded px-3 py-1" disabled={busy || !assetId} onClick={() => run(() => api.provenance.events(assetId))}>Audit events</button>
        </div>
        {result && (
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto max-h-96">
            {JSON.stringify(result, null, 2)}
          </pre>
        )}
      </div>
    </div>
  );
}
