"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, Empty, ErrorNote, Loading, PageHeader, Stat, StatusChip, timeAgo } from "@/components/ui";
import { IconPlus } from "@/components/icons";

export default function ProjectsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [name, setName] = useState("");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try { const r = await api.projects.list({ page_size: 100 }); setItems(r.items || []); }
    catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function create() {
    if (!name.trim()) return;
    setBusy(true); setErr("");
    try { await api.projects.create({ name, platform_targets: [] }); setName(""); await load(); }
    catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(false); }
  }

  if (loading) return <Loading label="Loading projects" />;

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Projects" subtitle="Production projects and their platform targets." />

      {err && <ErrorNote message={err} onRetry={() => void load()} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Projects" value={items.length} hint="all statuses" />
        <Stat label="Active" value={items.filter((p) => p.status === "ACTIVE").length} hint="in production" />
        <Stat label="Draft" value={items.filter((p) => p.status === "DRAFT").length} hint="not started" />
        <Stat label="Platform targets" value={items.reduce((n, p) => n + (p.platform_targets?.length || 0), 0)} hint="across projects" />
      </div>

      <Card>
        <div className="flex flex-wrap gap-2 p-4">
          <input className="input flex-1" placeholder="New project name" value={name} onChange={(e) => setName(e.target.value)} aria-label="New project name" />
          <button className="btn btn-primary" type="button" disabled={busy || !name.trim()} onClick={() => void create()}>
            <IconPlus className="h-3.5 w-3.5" /> {busy ? "Creating…" : "Create project"}
          </button>
        </div>
      </Card>

      {items.length === 0 ? <Card><Empty title="No projects yet" hint="Create a project to group production work." /></Card> : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {items.map((p) => (
            <Card key={p.id} className="p-4">
              <div className="flex items-start justify-between gap-2">
                <h3 className="text-[13px] font-semibold">{p.name}</h3>
                <StatusChip status={p.status} />
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {(p.platform_targets || []).length ? p.platform_targets.map((t: string) => <span key={t} className="chip">{t}</span>) : <span className="chip">no platform target</span>}
              </div>
              <div className="mt-3 text-[10.5px] faint">updated {timeAgo(p.updated_at)}</div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
