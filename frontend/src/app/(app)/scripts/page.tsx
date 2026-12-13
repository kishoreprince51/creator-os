"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function ScriptsPage() {
  const [briefs, setBriefs] = useState<any[]>([]);
  const [topic, setTopic] = useState("");

  const load = async () => {
    setBriefs(await api.scripts.listBriefs());
  };
  useEffect(() => { load(); }, []);

  const create = async () => {
    await api.scripts.createBrief({ topic: topic || "New topic", content_mode: "FACTUAL_EDUCATIONAL" });
    setTopic("");
    await load();
  };

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Script Studio</h1>
      <div className="flex gap-2">
        <input className="border px-2 py-1" placeholder="Topic" value={topic} onChange={(e) => setTopic(e.target.value)} />
        <button className="px-3 py-1 bg-blue-600 text-white rounded" onClick={create}>Create Brief</button>
      </div>
      <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(briefs, null, 2)}</pre>
    </div>
  );
}
