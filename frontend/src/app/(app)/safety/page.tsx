"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function SafetyPage() {
  const [dashboard, setDashboard] = useState<any>(null);
  const [findings, setFindings] = useState<any[]>([]);
  const [quarantine, setQuarantine] = useState<any[]>([]);

  const load = async () => {
    setDashboard(await api.safety.dashboard());
    setFindings(await api.safety.findings());
    setQuarantine(await api.safety.quarantine());
  };
  useEffect(() => { load(); }, []);

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Content Safety Center</h1>
      <pre className="text-xs bg-slate-50 p-2 rounded">{JSON.stringify(dashboard, null, 2)}</pre>
      <div className="grid grid-cols-2 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Findings</h2>
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(findings, null, 2)}</pre>
        </div>
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Quarantine</h2>
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(quarantine, null, 2)}</pre>
        </div>
      </div>
    </div>
  );
}
