"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function ProductionPage() {
  const [projects, setProjects] = useState<any[]>([]);
  const [reviews, setReviews] = useState<any[]>([]);

  const load = async () => {
    setProjects(await api.production.projects());
    setReviews(await api.production.reviews());
  };
  useEffect(() => { load(); }, []);

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Production Studio</h1>
      <div className="grid grid-cols-2 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Projects</h2>
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(projects, null, 2)}</pre>
        </div>
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Review Queue</h2>
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(reviews, null, 2)}</pre>
        </div>
      </div>
    </div>
  );
}
