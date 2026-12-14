"use client";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, StatusChip, timeAgo } from "@/components/ui";
import { IconArrow, IconCube, IconStudio } from "@/components/icons";

type Tab = "content" | "projects" | "media";

export default function StudioPage() {
  const [tab, setTab] = useState<Tab>("content");
  const [creative, setCreative] = useState<any[]>([]);
  const [projects, setProjects] = useState<any[]>([]);
  const [media, setMedia] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const file = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    setErr("");
    try {
      const [c, p, m] = await Promise.all([api.creator.listProjects(), api.projects.list({ page_size: 100 }), api.media.list()]);
      setCreative(c?.items || c || []); setProjects(p?.items || []); setMedia(m?.items || m || []);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function upload(f: File) {
    setUploading(true);
    try { await api.media.upload(f); await load(); }
    catch (e: any) { setErr(String(e?.message || e)); }
    finally { setUploading(false); }
  }

  if (loading) return <Loading label="Loading studio" />;

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Content Studio" subtitle="Every brief, script, asset and render in one place.">
        <Link href="/workflows" className="btn btn-primary btn-sm">New production <IconArrow className="h-3.5 w-3.5" /></Link>
      </PageHeader>

      {err && <ErrorNote message={err} onRetry={() => void load()} />}

      <div className="flex gap-1 rounded-xl border p-1" style={{ borderColor: "var(--border)", background: "var(--surface)" }}>
        {([["content", `Creative projects (${creative.length})`], ["projects", `Projects (${projects.length})`], ["media", `Media (${media.length})`]] as const).map(([k, label]) => (
          <button key={k} type="button" onClick={() => setTab(k)}
            className="flex-1 rounded-lg px-3 py-2 text-[12.5px] font-medium transition-colors"
            style={tab === k ? { background: "var(--accent-soft)", color: "var(--accent)" } : { color: "var(--text-muted)" }}>
            {label}
          </button>
        ))}
      </div>

      {tab === "content" && (
        creative.length === 0 ? (
          <Card><Empty title="No creative projects" hint="A workflow creates a creative project with a brief, script and voice." action={<Link className="btn btn-primary btn-sm mt-2" href="/workflows">Start a production</Link>} /></Card>
        ) : (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {creative.map((p) => (
              <Card key={p.id} className="overflow-hidden">
                <div className="flex h-28 items-center justify-center"
                  style={{ background: "linear-gradient(135deg, var(--accent-soft), var(--surface-2))" }}>
                  <IconStudio className="h-7 w-7" style={{ color: "var(--accent)" }} />
                </div>
                <div className="p-4">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-[13px] font-semibold leading-snug">{p.title}</h3>
                    <StatusChip status={p.status} />
                  </div>
                  <p className="mt-1 line-clamp-2 text-[11.5px] muted">{p.topic || p.objective || "No topic."}</p>
                  <div className="mt-2 flex flex-wrap gap-1">
                    <span className="chip">{p.content_type || "video"}</span>
                    <span className="chip">{p.language || "en"}</span>
                    <span className="chip">{p.target_duration || "?"}s</span>
                  </div>
                  <div className="mt-3 flex items-center justify-between text-[10.5px] faint">
                    <span>{timeAgo(p.created_at)}</span>
                    <Link href={`/creator`} style={{ color: "var(--accent)" }}>Open in creative →</Link>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )
      )}

      {tab === "projects" && (
        <Card>
          <CardHeader title="Projects" subtitle="Production projects and their status" />
          {projects.length === 0 ? <Empty title="No projects" hint="Projects appear when a workflow starts." /> : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[12px]">
                <thead className="text-[10.5px] uppercase tracking-wide faint">
                  <tr className="border-b" style={{ borderColor: "var(--border)" }}>
                    <th className="px-4 py-2 font-medium">Name</th><th className="px-4 py-2 font-medium">Topic</th>
                    <th className="px-4 py-2 font-medium">Platforms</th><th className="px-4 py-2 font-medium">Status</th>
                    <th className="px-4 py-2 font-medium">Updated</th>
                  </tr>
                </thead>
                <tbody>
                  {projects.map((p) => (
                    <tr key={p.id} className="border-b last:border-0" style={{ borderColor: "var(--border)" }}>
                      <td className="px-4 py-2 font-medium">{p.name}</td>
                      <td className="max-w-[280px] truncate px-4 py-2 muted">{p.topic || "—"}</td>
                      <td className="px-4 py-2 faint">{(p.platform_targets || []).join(", ") || "—"}</td>
                      <td className="px-4 py-2"><StatusChip status={p.status} /></td>
                      <td className="px-4 py-2 faint">{timeAgo(p.updated_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {tab === "media" && (
        <Card>
          <CardHeader title="Media library" subtitle="Uploaded assets. Uploads are stored by the backend."
            action={<button className="btn btn-sm" type="button" disabled={uploading} onClick={() => file.current?.click()}>
              {uploading ? "Uploading…" : "Upload file"}
            </button>} />
          <input ref={file} type="file" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) void upload(f); e.target.value = ""; }} />
          {media.length === 0 ? <Empty title="No media yet" hint="Upload video, audio or images to use in a production." /> : (
            <div className="grid gap-2 p-4 sm:grid-cols-2 xl:grid-cols-3">
              {media.map((m) => (
                <div key={m.id} className="flex items-center gap-3 rounded-lg border px-3 py-2.5" style={{ borderColor: "var(--border)" }}>
                  <IconCube className="h-5 w-5" style={{ color: "var(--text-faint)" }} />
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-[12px] font-medium">{m.original_filename}</div>
                    <div className="text-[10.5px] faint">{m.media_type} · {(m.file_size / 1024 / 1024).toFixed(1)} MB · {timeAgo(m.created_at)}</div>
                  </div>
                  <StatusChip status={m.status} />
                </div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
