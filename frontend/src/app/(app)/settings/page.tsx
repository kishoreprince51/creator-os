"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useSession } from "@/lib/session";
import { Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, StatusChip } from "@/components/ui";
import {
  IconActivity, IconArrow, IconBell, IconCube, IconLayers, IconShield, IconSliders, IconStudio, IconTrend, IconUsers,
} from "@/components/icons";

const MODULES = [
  ["/research", "Research", "Sources, runs and findings", IconLayers],
  ["/models", "AI models", "Providers, routing and hardware", IconCube],
  ["/integrations", "Integrations", "Connectors and credentials status", IconSliders],
  ["/releases", "Releases", "Clearance and release evidence", IconShield],
  ["/authenticity", "Authenticity", "Provenance and C2PA records", IconShield],
  ["/analytics", "Analytics", "Performance and recommendations", IconTrend],
  ["/notifications", "Notifications", "System and workflow events", IconBell],
  ["/manager", "Manager console", "Plan an instruction directly", IconUsers],
  ["/research", "Discovery", "GitHub, models and papers", IconActivity],
] as const;

export default function SettingsPage() {
  const user = useSession();
  const [items, setItems] = useState<any[]>([]);
  const [key, setKey] = useState("feature_flag");
  const [value, setValue] = useState("{}");
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try { setItems(await api.settings.list()); } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => {
    void load();
    setTheme(document.documentElement.classList.contains("dark") ? "dark" : "light");
  }, [load]);

  function applyTheme(next: "light" | "dark") {
    setTheme(next);
    document.documentElement.classList.toggle("dark", next === "dark");
    localStorage.setItem("creatoros-theme", next);
  }

  async function upsert() {
    let parsed: any;
    try { parsed = JSON.parse(value); }
    catch { setErr("Value must be valid JSON."); return; }
    setBusy(true); setErr("");
    try { await api.settings.upsert({ key, value: parsed }); await load(); }
    catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(false); }
  }

  if (loading) return <Loading label="Loading settings" />;

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Settings" subtitle="Appearance, workspace and every secondary module." />

      {err && <ErrorNote message={err} onRetry={() => void load()} />}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Appearance" subtitle="Themes apply to this browser" />
          <div className="flex gap-2 p-4">
            {(["light", "dark"] as const).map((t) => (
              <button key={t} type="button" onClick={() => applyTheme(t)}
                className="flex-1 rounded-xl border px-4 py-3 text-left transition-colors"
                style={{ borderColor: theme === t ? "var(--accent)" : "var(--border)", background: theme === t ? "var(--accent-soft)" : "var(--surface)" }}>
                <div className="text-[12.5px] font-medium capitalize">{t}</div>
                <div className="mt-0.5 text-[10.5px] faint">{t === "light" ? "Bright surfaces for daylight" : "Dark surfaces for low light"}</div>
              </button>
            ))}
          </div>
        </Card>

        <Card>
          <CardHeader title="Workspace" subtitle="Current account" />
          <div className="space-y-2 p-4 text-[12px]">
            <Field label="Name" value={user?.full_name || "—"} />
            <Field label="Email" value={user?.email || "—"} />
            <Field label="Role" value={<span className="capitalize">{user?.role || "—"}</span>} />
            <Field label="Status" value={<StatusChip status={user?.is_active ? "ACTIVE" : "INACTIVE"} label={user?.is_active ? "active" : "inactive"} />} />
          </div>
        </Card>
      </div>

      <Card>
        <CardHeader title="Modules" subtitle="Secondary features live here and in the contextual sidebar" />
        <div className="grid gap-2 p-4 sm:grid-cols-2 xl:grid-cols-3">
          {MODULES.map(([href, title, desc, Icon]) => (
            <Link key={title} href={href}
              className="group flex items-center gap-3 rounded-xl border px-3.5 py-3 transition-colors hover:bg-[var(--surface-2)]"
              style={{ borderColor: "var(--border)" }}>
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg" style={{ background: "var(--surface-2)", color: "var(--text-muted)" }}>
                <Icon className="h-4 w-4" />
              </span>
              <div className="min-w-0 flex-1">
                <div className="truncate text-[12px] font-medium">{title}</div>
                <div className="truncate text-[10.5px] faint">{desc}</div>
              </div>
              <IconArrow className="h-3.5 w-3.5 text-[var(--text-faint)] transition-transform group-hover:translate-x-0.5" />
            </Link>
          ))}
        </div>
      </Card>

      <Card>
        <CardHeader title="System settings" subtitle="Key and JSON value stored by the backend" />
        <div className="space-y-3 p-4">
          <div className="grid gap-2 sm:grid-cols-[220px_1fr_auto]">
            <input className="input" placeholder="key" value={key} onChange={(e) => setKey(e.target.value)} aria-label="Setting key" />
            <input className="input" placeholder='{"a":1}' value={value} onChange={(e) => setValue(e.target.value)} aria-label="Setting JSON value" />
            <button className="btn btn-primary" type="button" disabled={busy || !key.trim()} onClick={() => void upsert()}>
              {busy ? "Saving…" : "Save setting"}
            </button>
          </div>
          {items.length === 0 ? <Empty title="No settings stored" hint="Add a key and a JSON value above." /> : (
            <ul className="divide-y rounded-xl border" style={{ borderColor: "var(--border)" }}>
              {items.map((s) => (
                <li key={s.id} className="px-4 py-2.5">
                  <div className="text-[12px] font-medium">{s.key}</div>
                  <pre className="mt-1 overflow-auto text-[10.5px]" style={{ color: "var(--text-muted)" }}>{JSON.stringify(s.value)}</pre>
                </li>
              ))}
            </ul>
          )}
        </div>
      </Card>

      <Card>
        <CardHeader title="About this build" subtitle="Values come from the running backend" />
        <div className="grid gap-2 p-4 text-[12px] sm:grid-cols-3">
          <div className="rounded-xl border px-3.5 py-3" style={{ borderColor: "var(--border)" }}>
            <div className="text-[10.5px] faint">Application</div>
            <div className="mt-0.5 font-medium">CreatorOS AI 1.0.0</div>
          </div>
          <div className="rounded-xl border px-3.5 py-3" style={{ borderColor: "var(--border)" }}>
            <div className="text-[10.5px] faint">Frontend</div>
            <div className="mt-0.5 font-medium">Command centre</div>
          </div>
          <Link href="/control" className="rounded-xl border px-3.5 py-3 transition-colors hover:bg-[var(--surface-2)]" style={{ borderColor: "var(--border)" }}>
            <div className="text-[10.5px] faint">Back to</div>
            <div className="mt-0.5 font-medium">Control Centre</div>
          </Link>
        </div>
      </Card>
    </div>
  );
}

function Field({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-lg border px-3 py-2" style={{ borderColor: "var(--border)" }}>
      <span className="text-[11px] faint">{label}</span>
      <span className="truncate font-medium">{value}</span>
    </div>
  );
}
