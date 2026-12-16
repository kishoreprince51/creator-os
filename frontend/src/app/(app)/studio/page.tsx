"use client";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import {
  Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, Progress, Spinner, StatusChip, Tabs, timeAgo,
} from "@/components/ui";
import {
  IconArrow, IconCube, IconPlay, IconPlus, IconStudio, IconUpload,
} from "@/components/icons";

type Tab = "overview" | "scripts" | "assets" | "edit" | "publish";

function asList(v: any): any[] {
  if (Array.isArray(v)) return v;
  return v?.items || [];
}

export default function StudioPage() {
  const [tab, setTab] = useState<Tab>("overview");
  const [creative, setCreative] = useState<any[]>([]);
  const [projects, setProjects] = useState<any[]>([]);
  const [media, setMedia] = useState<any[]>([]);
  const [editorProjects, setEditorProjects] = useState<any[]>([]);
  const [renderJobs, setRenderJobs] = useState<any[]>([]);
  const [campaigns, setCampaigns] = useState<any[]>([]);
  const [pubDash, setPubDash] = useState<any>(null);
  const [accounts, setAccounts] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [brief, setBrief] = useState<any>(null);
  const [scripts, setScripts] = useState<any[]>([]);
  const [epDetail, setEpDetail] = useState<any>(null);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const file = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    setErr("");
    try {
      const [c, p, m, ep, rj, ca, pd, ac] = await Promise.all([
        api.creator.listProjects(), api.projects.list({ page_size: 100 }), api.media.list(),
        api.editor.listProjects(), api.editor.listJobs(), api.publishing.campaigns(),
        api.publishing.dashboard(), api.publishing.accounts(),
      ]);
      const cl = asList(c);
      setCreative(cl); setProjects(asList(p)); setMedia(asList(m)); setEditorProjects(asList(ep));
      setRenderJobs(asList(rj)); setCampaigns(asList(ca)); setPubDash(pd); setAccounts(asList(ac));
      setSelected((prev: any) => prev || cl[0] || null);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  useEffect(() => {
    if (!selected) { setBrief(null); setScripts([]); return; }
    api.creator.getBrief(selected.id).then(setBrief).catch(() => setBrief(null));
    api.creator.listScripts(selected.id).then((s) => setScripts(asList(s))).catch(() => setScripts([]));
  }, [selected]);

  async function upload(f: File) {
    setBusy("upload");
    try { await api.media.upload(f); await load(); }
    catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(""); }
  }

  async function generateScript() {
    if (!selected) return;
    setBusy("script"); setErr("");
    try {
      await api.creator.generateScript(selected.id, { style: "short" });
      setScripts(asList(await api.creator.listScripts(selected.id)));
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(""); }
  }

  async function openEditorProject(id: string) {
    try { setEpDetail(await api.editor.getProject(id)); }
    catch (e: any) { setErr(String(e?.message || e)); }
  }

  async function createEditorProject() {
    if (!selected) return;
    setBusy("editor");
    try {
      const r = await api.editor.createProject({ creative_project_id: selected.id, name: selected.title });
      await load();
      if (r?.id) await openEditorProject(r.id);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(""); }
  }

  async function renderTimeline(tid: string) {
    setBusy("render"); setErr("");
    try {
      await api.editor.render(tid);
      setRenderJobs(asList(await api.editor.listJobs()));
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(""); }
  }

  if (loading) return <Loading label="Loading studio" />;

  const videos = media.filter((m) => m.media_type === "video");
  const readyTracks = [
    { label: "Creative project with brief", ok: !!brief?.content && !brief.content.error },
    { label: "Script ready", ok: scripts.length > 0 },
    { label: "Media assets uploaded", ok: media.length > 0 },
    { label: "Connected social account", ok: accounts.some((a) => a.connection_status === "CONNECTED") },
    { label: "Approved publishing campaign", ok: campaigns.some((c) => ["APPROVED", "COMPLETED"].includes(c.status)) },
  ];

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Content Studio" subtitle="Briefs, scripts, media, editing, rendering and publishing preparation in one workspace.">
        <button className="btn btn-sm" type="button" disabled={busy === "upload"} onClick={() => file.current?.click()}>
          {busy === "upload" ? <Spinner /> : <IconUpload className="h-3.5 w-3.5" />} Upload asset
        </button>
        <Link href="/workflows" className="btn btn-primary btn-sm">New production <IconArrow className="h-3.5 w-3.5" /></Link>
        <input ref={file} type="file" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) void upload(f); e.target.value = ""; }} />
      </PageHeader>

      {err && <ErrorNote message={err} onRetry={() => void load()} />}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs value={tab} onChange={setTab} tabs={[
          { key: "overview", label: "Overview", count: creative.length },
          { key: "scripts", label: "Scripts", count: scripts.length },
          { key: "assets", label: "Assets", count: media.length },
          { key: "edit", label: "Edit and render", count: renderJobs.length },
          { key: "publish", label: "Publish prep", count: campaigns.length },
        ]} />
        {selected && tab !== "overview" && tab !== "assets" && (
          <select className="select w-64" value={selected.id} onChange={(e) => setSelected(creative.find((c) => c.id === e.target.value) || null)} aria-label="Select creative project">
            {creative.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}
          </select>
        )}
      </div>

      {tab === "overview" && (
        <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
          <div className="space-y-4">
            {creative.length === 0 ? (
              <Card><Empty title="No creative projects" hint="Run a workflow to create a brief, script and voice." action={<Link href="/workflows" className="btn btn-primary btn-sm mt-2">Start a production</Link>} /></Card>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2 2xl:grid-cols-3">
                {creative.map((c) => (
                  <button key={c.id} type="button" onClick={() => setSelected(c)}
                    className="card overflow-hidden text-left transition-all hover:-translate-y-0.5 hover:shadow-lg"
                    style={{ borderColor: selected?.id === c.id ? "var(--accent)" : "var(--border)" }}>
                    <div className="relative flex aspect-video items-center justify-center overflow-hidden"
                      style={{ background: "linear-gradient(135deg, var(--accent-soft), var(--surface-2))" }}>
                      {videos[0] ? (
                        <video className="h-full w-full object-cover opacity-90" preload="metadata" muted playsInline src={api.media.contentUrl(videos[0].id)} />
                      ) : (
                        <IconStudio className="h-8 w-8" style={{ color: "var(--accent)" }} />
                      )}
                      <span className="absolute left-2 top-2"><StatusChip status={c.status} /></span>
                    </div>
                    <div className="p-3.5">
                      <div className="line-clamp-2 text-[13px] font-semibold leading-snug">{c.title}</div>
                      <div className="mt-1 line-clamp-1 text-[11px] muted">{c.topic || "No topic"}</div>
                      <div className="mt-2 flex flex-wrap gap-1">
                        <span className="chip">{c.content_type || "video"}</span>
                        <span className="chip">{c.language || "en"}</span>
                      </div>
                    </div>
                  </button>
                ))}
              </div>
            )}

            <Card>
              <CardHeader title="Recent media" subtitle="Real files from the media library" action={<Link className="btn btn-sm" href="/media">Open library</Link>} />
              {media.length === 0 ? <Empty title="No media yet" hint="Upload video, audio or images to use in a production." /> : (
                <div className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-3">
                  {media.slice(0, 3).map((m) => <MediaPreview key={m.id} asset={m} />)}
                </div>
              )}
            </Card>
          </div>

          <div className="space-y-4">
            <Card>
              <CardHeader title="Selected production" subtitle={selected ? selected.title : "Choose a project"} />
              {selected ? (
                <div className="space-y-3 p-4 text-[12px]">
                  <div className="flex flex-wrap gap-1.5">
                    <StatusChip status={selected.status} />
                    <span className="chip">{selected.language || "en"}</span>
                  </div>
                  <div><div className="text-[11px] faint">Topic</div><div className="mt-0.5 muted">{selected.topic || "—"}</div></div>
                  {brief?.content && !brief.content.error ? (
                    <div><div className="text-[11px] faint">Hook</div><div className="mt-0.5 muted">{String(brief.content.hook || brief.content.suggested_title || "—").slice(0, 220)}</div></div>
                  ) : (
                    <div className="rounded-lg px-3 py-2 text-[11.5px]" style={{ background: "var(--warn-soft)", color: "var(--warn)" }}>
                      No brief is stored for this project.
                    </div>
                  )}
                  <div className="flex gap-2">
                    <button className="btn btn-sm flex-1" type="button" onClick={() => setTab("scripts")}>Scripts</button>
                    <button className="btn btn-sm flex-1" type="button" onClick={() => setTab("edit")}>Edit</button>
                  </div>
                </div>
              ) : <Empty title="Nothing selected" hint="Pick a creative project to see its brief and quick actions." />}
            </Card>

            <Card>
              <CardHeader title="Projects" subtitle={`${projects.length} production project(s)`} action={<Link className="btn btn-sm" href="/projects">Open</Link>} />
              {projects.length === 0 ? <Empty title="No projects yet" /> : (
                <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                  {projects.slice(0, 5).map((p) => (
                    <li key={p.id} className="flex items-center justify-between gap-2 px-4 py-2.5">
                      <div className="min-w-0">
                        <div className="truncate text-[12px] font-medium">{p.name}</div>
                        <div className="truncate text-[10.5px] faint">{(p.platform_targets || []).join(", ") || "no platform"} · {timeAgo(p.updated_at)}</div>
                      </div>
                      <StatusChip status={p.status} />
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      )}

      {tab === "scripts" && (
        creative.length === 0 ? <Card><Empty title="No creative projects" hint="Start a workflow to create a brief and script." /></Card> :
        <div className="grid gap-4 lg:grid-cols-[1fr_1fr]">
          <Card>
            <CardHeader title="Creative brief" subtitle={brief ? `version ${brief.version} · ${brief.status}` : "No brief yet"}
              action={<button className="btn btn-sm" type="button" disabled={!selected || busy === "script"} onClick={() => void generateScript()}>
                {busy === "script" ? <Spinner /> : <IconPlay className="h-3.5 w-3.5" />} Generate script
              </button>} />
            {brief?.content && !brief.content.error ? (
              <div className="space-y-3 p-4 text-[12px]">
                {["suggested_title", "opening_hook", "core_message", "main_narrative", "closing", "call_to_action", "visual_direction", "narration_direction"].map((k) =>
                  brief.content[k] ? (
                    <div key={k}>
                      <div className="text-[10.5px] font-medium faint">{k.replaceAll("_", " ")}</div>
                      <div className="mt-0.5 whitespace-pre-wrap muted">{String(brief.content[k])}</div>
                    </div>
                  ) : null,
                )}
              </div>
            ) : (
              <Empty title="No usable brief" hint={brief?.content?.error || "The brief appears when the brief stage runs."} />
            )}
          </Card>

          <Card>
            <CardHeader title="Scripts" subtitle={`${scripts.length} version(s)`} />
            {scripts.length === 0 ? <Empty title="No scripts yet" hint="Press Generate script. This uses the local model and can take 1–2 minutes." /> : (
              <div className="space-y-3 p-4">
                {scripts.map((s) => {
                  const c = s.content || {};
                  return (
                    <div key={s.id} className="rounded-xl border p-3.5" style={{ borderColor: "var(--border)" }}>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[12.5px] font-semibold">{s.title || c.title || "Untitled script"}</span>
                        <span className="chip">v{s.version}</span>
                      </div>
                      {c.narration && <p className="mt-2 whitespace-pre-wrap text-[12px] leading-relaxed muted">{c.narration}</p>}
                      {Array.isArray(c.main_content) && c.main_content.length > 0 && (
                        <ul className="mt-2 space-y-1 text-[11.5px] muted">
                          {(c.main_content as any[]).slice(0, 5).map((x, i) => <li key={i}>• {typeof x === "string" ? x : JSON.stringify(x)}</li>)}
                        </ul>
                      )}
                      {c.format === "plain_text" && <span className="chip mt-2">plain text narration</span>}
                    </div>
                  );
                })}
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === "assets" && (
        <Card>
          <CardHeader title="Assets" subtitle={`${media.length} file(s) in the media library`}
            action={<button className="btn btn-sm" type="button" disabled={busy === "upload"} onClick={() => file.current?.click()}>
              {busy === "upload" ? "Uploading…" : "Upload file"}
            </button>} />
          {media.length === 0 ? <Empty title="No media yet" hint="Upload video, audio or images to use in a production." /> : (
            <div className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {media.map((m) => <MediaPreview key={m.id} asset={m} />)}
            </div>
          )}
        </Card>
      )}

      {tab === "edit" && (
        <div className="grid gap-4 lg:grid-cols-[340px_1fr]">
          <Card>
            <CardHeader title="Editing projects" subtitle={`${editorProjects.length} project(s)`}
              action={<button className="btn btn-sm" type="button" disabled={!selected || busy === "editor"} onClick={() => void createEditorProject()}>
                {busy === "editor" ? <Spinner /> : <IconPlus className="h-3.5 w-3.5" />} New from project
              </button>} />
            {editorProjects.length === 0 ? <Empty title="No editing projects" hint="Create one from the selected creative project." /> : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {editorProjects.map((ep) => (
                  <li key={ep.id}>
                    <button type="button" onClick={() => void openEditorProject(ep.id)}
                      className="flex w-full items-center justify-between gap-2 px-4 py-3 text-left hover:bg-[var(--surface-2)]">
                      <span className="truncate text-[12.5px] font-medium">{ep.name}</span>
                      <StatusChip status={ep.status} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <div className="space-y-4">
            <Card>
              <CardHeader title={epDetail ? `Timelines: ${epDetail.name}` : "Timeline"} subtitle="Render a timeline with the local FFmpeg renderer" />
              {epDetail ? (
                <div className="space-y-2 p-4">
                  {(epDetail.timelines || []).map((tl: any) => (
                    <div key={tl.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border px-3.5 py-3" style={{ borderColor: "var(--border)" }}>
                      <div>
                        <div className="text-[12.5px] font-medium">Timeline v{tl.version}</div>
                        <div className="text-[11px] faint">duration {tl.duration ?? 0}s · {((tl.data?.tracks) || []).length} track(s)</div>
                      </div>
                      <button className="btn btn-primary btn-sm" type="button" disabled={busy === "render"} onClick={() => void renderTimeline(tl.id)}>
                        {busy === "render" ? <Spinner /> : <IconPlay className="h-3.5 w-3.5" />} Render
                      </button>
                    </div>
                  ))}
                </div>
              ) : <Empty title="Select an editing project" hint="Pick a project on the left to see its timelines." />}
            </Card>

            <Card>
              <CardHeader title="Render jobs" subtitle={`${renderJobs.length} job(s)`} action={<Link className="btn btn-sm" href="/editor">Open editor</Link>} />
              {renderJobs.length === 0 ? <Empty title="No render jobs yet" /> : (
                <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                  {renderJobs.map((j) => (
                    <li key={j.id} className="px-4 py-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[12px] font-medium">Job {j.id.slice(0, 8)}</span>
                        <StatusChip status={j.status} />
                      </div>
                      <div className="mt-2"><Progress value={j.progress || 0} /></div>
                      {j.error && <div className="mt-1.5 text-[11px]" style={{ color: "var(--danger)" }}>{j.error}</div>}
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      )}

      {tab === "publish" && (
        <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
          <Card>
            <CardHeader title="Publishing preparation" subtitle="Campaigns and their independent platform jobs" action={<Link className="btn btn-sm" href="/publishing">Open publishing jobs</Link>} />
            {campaigns.length === 0 ? <Empty title="No publishing campaigns" hint="Create a campaign in Publishing jobs after approval." /> : (
              <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                {campaigns.map((c) => (
                  <li key={c.id} className="px-4 py-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[12.5px] font-medium">{c.name || c.asset_id}</span>
                      <StatusChip status={c.status} />
                    </div>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {(c.jobs || []).map((j: any) => (
                        <span key={j.id} className="chip">{j.platform}: {j.state.toLowerCase().replaceAll("_", " ")}</span>
                      ))}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <div className="space-y-4">
            <Card>
              <CardHeader title="Readiness" subtitle="What is done and what is missing" />
              <ul className="space-y-2 p-4">
                {readyTracks.map((r) => (
                  <li key={r.label} className="flex items-center justify-between gap-2 text-[12px]">
                    <span className={r.ok ? "" : "muted"}>{r.label}</span>
                    <span className={`chip ${r.ok ? "chip-ok" : "chip-warn"}`}>{r.ok ? "ready" : "waiting"}</span>
                  </li>
                ))}
              </ul>
            </Card>
            <Card>
              <CardHeader title="Publishing status" subtitle="Stored platform results" />
              <div className="grid grid-cols-2 gap-2 p-4 text-center">
                {[["Published", pubDash?.published], ["Scheduled", pubDash?.scheduled], ["Failed", pubDash?.failed], ["Blocked", pubDash?.blocked]].map(([l, v]) => (
                  <div key={String(l)} className="rounded-xl border py-2.5" style={{ borderColor: "var(--border)" }}>
                    <div className="text-[10.5px] faint">{l}</div>
                    <div className="text-lg font-semibold">{v ?? 0}</div>
                  </div>
                ))}
              </div>
              <div className="px-4 pb-4"><Link href="/control/accounts" className="btn btn-sm w-full">Manage social accounts</Link></div>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}

function MediaPreview({ asset }: { asset: any }) {
  const isVideo = asset.media_type === "video";
  const isImage = asset.media_type === "image";
  return (
    <div className="overflow-hidden rounded-xl border" style={{ borderColor: "var(--border)" }}>
      <div className="relative flex aspect-video items-center justify-center overflow-hidden" style={{ background: "linear-gradient(135deg, var(--accent-soft), var(--surface-2))" }}>
        {isVideo ? (
          <video className="h-full w-full object-cover" preload="metadata" muted playsInline controls src={api.media.contentUrl(asset.id)} />
        ) : isImage ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img className="h-full w-full object-cover" src={api.media.contentUrl(asset.id)} alt={asset.filename} />
        ) : (
          <IconCube className="h-7 w-7" style={{ color: "var(--accent)" }} />
        )}
        <span className="absolute bottom-1.5 right-1.5 rounded-md bg-black/65 px-1.5 py-0.5 text-[9.5px] font-medium text-white">{asset.media_type}</span>
      </div>
      <div className="p-3">
        <div className="truncate text-[12px] font-medium">{asset.filename}</div>
        <div className="mt-0.5 flex items-center justify-between text-[10.5px] faint">
          <span>{asset.duration ? `${Math.round(asset.duration)}s` : `${(asset.file_size / 1024 / 1024).toFixed(1)} MB`}</span>
          <StatusChip status={asset.status} />
        </div>
      </div>
    </div>
  );
}
