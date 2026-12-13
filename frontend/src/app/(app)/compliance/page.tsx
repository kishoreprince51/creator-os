"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function CompliancePage() {
  const [dashboard, setDashboard] = useState<any>(null);
  const [rights, setRights] = useState<any[]>([]);
  const [consent, setConsent] = useState<any[]>([]);
  const [policies, setPolicies] = useState<any[]>([]);
  const [reviews, setReviews] = useState<any[]>([]);

  const load = async () => {
    setDashboard(await api.compliance.dashboard());
    setRights(await api.compliance.rights());
    setConsent(await api.compliance.consent());
    setPolicies(await api.compliance.policies());
    setReviews(await api.compliance.reviews());
  };
  useEffect(() => { load(); }, []);

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-bold">Compliance Center</h1>
      <pre className="text-xs bg-slate-50 p-2 rounded">{JSON.stringify(dashboard, null, 2)}</pre>
      <div className="grid grid-cols-2 gap-4">
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Rights</h2>
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(rights, null, 2)}</pre>
        </div>
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Consent</h2>
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(consent, null, 2)}</pre>
        </div>
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Policies</h2>
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(policies, null, 2)}</pre>
        </div>
        <div className="border rounded p-3">
          <h2 className="font-semibold mb-2">Reviews</h2>
          <pre className="text-xs bg-slate-50 p-2 rounded overflow-auto">{JSON.stringify(reviews, null, 2)}</pre>
        </div>
      </div>
    </div>
  );
}
