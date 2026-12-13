"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function ModelsPage() {
  const [dashboard, setDashboard] = useState<any>(null);
  const [models, setModels] = useState<any[]>([]);
  const [providers, setProviders] = useState<any[]>([]);

  const load = async () => {
    setDashboard(await api.ai.dashboard());
    setModels(await api.ai.models());
    setProviders(await api.ai.providers());
  };
  useEffect(() => { load(); }, []);

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Model Intelligence Center</h1>
      <pre className="text-xs bg-slate-50 p-2 rounded">{JSON.stringify(dashboard, null, 2)}</pre>
      <div className="grid grid-cols-2 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Models</h2>
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(models, null, 2)}</pre>
        </div>
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Providers</h2>
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(providers, null, 2)}</pre>
        </div>
      </div>
    </div>
  );
}
