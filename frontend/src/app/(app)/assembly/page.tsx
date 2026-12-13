"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function AssemblyPage() {
  const [profiles, setProfiles] = useState<any[]>([]);
  const [variants, setVariants] = useState<any[]>([]);

  const load = async () => {
    setProfiles(await api.assembly.exportProfiles());
  };
  useEffect(() => { load(); }, []);

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Assembly Studio</h1>
      <div className="grid grid-cols-2 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Export Profiles</h2>
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(profiles, null, 2)}</pre>
        </div>
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Variants</h2>
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(variants, null, 2)}</pre>
        </div>
      </div>
    </div>
  );
}
