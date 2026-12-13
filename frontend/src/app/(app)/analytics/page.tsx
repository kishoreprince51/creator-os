"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function AnalyticsPage() {
  const [data, setData] = useState<any>({});
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    const [overview, videos, platforms, insights, recommendations, experiments, forecasts, reports, alerts, caps] =
      await Promise.all([
        api.analytics.overview(), api.analytics.videos(), api.analytics.platforms(),
        api.analytics.insights(), api.analytics.recommendations(), api.analytics.experiments(),
        api.analytics.forecasts(), api.analytics.reports(), api.analytics.alerts(),
        api.analytics.capabilities(),
      ]);
    setData({ overview, videos, platforms, insights, recommendations, experiments, forecasts, reports, alerts, caps });
    setLoading(false);
  }

  useEffect(() => { load().catch((e) => { console.error(e); setLoading(false); }); }, []);

  if (loading) return <div>Loading analytics...</div>;

  const ov = data.overview || {};
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Analytics Intelligence Center</h1>
      <p className="text-sm text-slate-500">
        Metrics shown are stored measurements only. Missing metrics are not displayed as zero.
      </p>

      <section className="rounded border p-4">
        <h2 className="mb-2 font-semibold">Executive overview</h2>
        <pre className="overflow-auto text-xs">{JSON.stringify(ov, null, 2)}</pre>
      </section>

      <section className="rounded border p-4">
        <h2 className="mb-2 font-semibold">Platform analytics</h2>
        <pre className="overflow-auto text-xs">{JSON.stringify(data.platforms, null, 2)}</pre>
      </section>

      <section className="rounded border p-4">
        <h2 className="mb-2 font-semibold">Video performance explorer</h2>
        <pre className="overflow-auto text-xs">{JSON.stringify(data.videos, null, 2)}</pre>
      </section>

      <section className="rounded border p-4">
        <h2 className="mb-2 font-semibold">Content intelligence</h2>
        <pre className="overflow-auto text-xs">{JSON.stringify(data.insights, null, 2)}</pre>
        <button className="mt-2 rounded bg-slate-900 px-3 py-1 text-white"
                onClick={() => api.analytics.analyze().then(load)}>Analyze</button>
      </section>

      <section className="rounded border p-4">
        <h2 className="mb-2 font-semibold">Recommendations</h2>
        <pre className="overflow-auto text-xs">{JSON.stringify(data.recommendations, null, 2)}</pre>
      </section>

      <section className="rounded border p-4">
        <h2 className="mb-2 font-semibold">Experiments</h2>
        <pre className="overflow-auto text-xs">{JSON.stringify(data.experiments, null, 2)}</pre>
      </section>

      <section className="rounded border p-4">
        <h2 className="mb-2 font-semibold">Forecasts</h2>
        <pre className="overflow-auto text-xs">{JSON.stringify(data.forecasts, null, 2)}</pre>
      </section>

      <section className="rounded border p-4">
        <h2 className="mb-2 font-semibold">Reports and alerts</h2>
        <pre className="overflow-auto text-xs">{JSON.stringify({ reports: data.reports, alerts: data.alerts }, null, 2)}</pre>
      </section>

      <section className="rounded border p-4">
        <h2 className="mb-2 font-semibold">Metric availability</h2>
        <pre className="overflow-auto text-xs">{JSON.stringify(data.caps, null, 2)}</pre>
      </section>
    </div>
  );
}
