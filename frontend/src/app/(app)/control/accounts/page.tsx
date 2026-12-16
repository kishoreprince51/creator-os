"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import {
  Card, CardHeader, Empty, ErrorNote, Loading, PageHeader, Stat, StatusChip, timeAgo,
} from "@/components/ui";
import {
  IconAlert, IconCheck, IconLink, IconRefresh, PlatformMark,
} from "@/components/icons";

const REQUIREMENTS: Record<string, { env: string[]; notes: string[] }> = {
  youtube: {
    env: ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET"],
    notes: [
      "Create a Google Cloud project and enable YouTube Data API v3.",
      "Add the redirect URI shown below to the OAuth client.",
      "Use a test channel first. Uploads are disabled in this build until the adapter is enabled.",
    ],
  },
  instagram: {
    env: ["INSTAGRAM_CLIENT_ID", "INSTAGRAM_CLIENT_SECRET"],
    notes: [
      "Create a Meta app with Instagram Graph API permissions.",
      "Use an Instagram professional (Creator or Business) account.",
      "Complete App Review for accounts you do not manage.",
    ],
  },
  tiktok: {
    env: ["TIKTOK_CLIENT_ID", "TIKTOK_CLIENT_SECRET"],
    notes: ["Create a TikTok developer app and request the Content Posting API.", "Direct Post needs an app audit."],
  },
};

export default function SocialAccountsPage() {
  const [accounts, setAccounts] = useState<any[]>([]);
  const [platforms, setPlatforms] = useState<any[]>([]);
  const [health, setHealth] = useState<Record<string, any>>({});
  const [notice, setNotice] = useState("");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [origin, setOrigin] = useState("");

  const load = useCallback(async () => {
    setErr("");
    try {
      const [a, p] = await Promise.all([api.publishing.accounts(), api.publishing.platforms()]);
      setAccounts(a); setPlatforms(p);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); setOrigin(window.location.origin); }, [load]);

  async function connect(platform: string) {
    setNotice(""); setErr(""); setBusy(platform);
    try {
      const r = await api.publishing.connect({ platform, redirect_uri: `${window.location.origin}/publishing` });
      if (r?.url) { window.location.href = r.url; return; }
      const missing = r?.missing?.length ? ` Missing settings: ${r.missing.join(", ")}.` : "";
      setNotice(`${platform}: ${r?.status || "not configured"}.${missing} Add the platform credentials on the server, then connect again.`);
    } catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(null); }
  }

  async function disconnect(id: string) {
    setBusy(id); setErr("");
    try { await api.publishing.disconnect(id); await load(); }
    catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(null); }
  }

  async function checkHealth(id: string) {
    setBusy(id);
    try { const h = await api.publishing.accountHealth(id); setHealth((prev) => ({ ...prev, [id]: h })); }
    catch (e: any) { setErr(String(e?.message || e)); }
    finally { setBusy(null); }
  }

  if (loading) return <Loading label="Loading social accounts" />;

  const connected = accounts.filter((a) => a.connection_status === "CONNECTED");
  const configuredPlatforms = platforms.filter((p) => p.credentials_configured).length;

  return (
    <div className="space-y-5 animate-in">
      <PageHeader title="Social Accounts" subtitle="Connect Instagram and YouTube with official OAuth. Tokens are stored encrypted on the server.">
        <button className="btn btn-sm" type="button" onClick={() => void load()}><IconRefresh className="h-3.5 w-3.5" /> Refresh</button>
      </PageHeader>

      {err && <ErrorNote message={err} onRetry={() => void load()} />}
      {notice && (
        <div className="flex items-start gap-2.5 rounded-xl px-4 py-3 text-[12px]" style={{ background: "var(--warn-soft)", color: "var(--warn)" }}>
          <IconAlert className="mt-0.5 h-4 w-4 shrink-0" />{notice}
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Connected accounts" value={connected.length} tone={connected.length ? "ok" : "default"} hint="ready for publishing jobs" />
        <Stat label="Account records" value={accounts.length} hint={`${accounts.length - connected.length} disconnected`} />
        <Stat label="Platforms configured" value={`${configuredPlatforms}/${platforms.length}`} hint="server credentials present" />
        <Stat label="Supported platforms" value={platforms.length} hint="YouTube, Instagram, TikTok" />
      </div>

      <section>
        <div className="mb-2 text-[12.5px] font-semibold">Connect a platform</div>
        <div className="grid gap-4 lg:grid-cols-3">
          {platforms.map((p) => {
            const req = REQUIREMENTS[p.platform] || { env: [], notes: [] };
            const accountsForPlatform = accounts.filter((a) => a.platform === p.platform);
            return (
              <Card key={p.platform} className="flex flex-col">
                <div className="flex items-start gap-3 border-b px-4 py-4" style={{ borderColor: "var(--border)" }}>
                  <PlatformMark platform={p.platform} size={20} />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-[13.5px] font-semibold">{p.name}</h3>
                      <StatusChip status={p.credentials_configured ? "CONNECTED" : "NOT_CONFIGURED"}
                        label={p.credentials_configured ? "credentials set" : "credentials missing"} />
                    </div>
                    <div className="mt-0.5 text-[11px] faint">{p.account_type} · {p.api_version}</div>
                  </div>
                </div>
                <div className="space-y-3 p-4 text-[11.5px]">
                  <div>
                    <div className="mb-1 text-[10.5px] font-medium faint">Required server settings</div>
                    <div className="flex flex-wrap gap-1.5">
                      {req.env.map((k) => (
                        <span key={k} className={`chip ${p.credentials_configured ? "chip-ok" : ""}`}>
                          {p.credentials_configured ? <IconCheck className="h-3 w-3" /> : null}{k}
                        </span>
                      ))}
                    </div>
                  </div>
                  <ul className="space-y-1.5 muted">
                    {req.notes.map((n) => <li key={n} className="flex gap-1.5"><span className="faint">•</span><span>{n}</span></li>)}
                  </ul>
                  <div className="rounded-lg px-3 py-2 text-[10.5px]" style={{ background: "var(--surface-2)", color: "var(--text-muted)" }}>
                    <div className="font-medium">Redirect URI</div>
                    <code className="break-all">{origin || "http://localhost:3000"}/publishing</code>
                    <div className="mt-1 faint">Callback endpoint: <code>/api/v1/publishing/accounts/callback</code></div>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {(p.granted_scopes || p.scopes || []).slice(0, 4).map((s: string) => <span key={s} className="chip">{s.split("/").pop()}</span>)}
                  </div>
                  <div className="text-[10.5px] faint">App review: {p.app_review}</div>
                  <button className="btn btn-primary btn-sm w-full" type="button" disabled={busy === p.platform} onClick={() => void connect(p.platform)}>
                    <IconLink className="h-3.5 w-3.5" />
                    {busy === p.platform ? "Opening…" : accountsForPlatform.length ? "Connect another account" : "Connect"}
                  </button>
                </div>
              </Card>
            );
          })}
        </div>
      </section>

      <section>
        <div className="mb-2 flex items-center justify-between">
          <div className="text-[12.5px] font-semibold">Your accounts</div>
          <span className="chip">{accounts.length}</span>
        </div>
        <Card>
          {accounts.length === 0 ? (
            <Empty title="No accounts connected yet" hint="Connect Instagram or YouTube above. You need the platform client credentials in the server environment first." />
          ) : (
            <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
              {accounts.map((a) => {
                const h = health[a.id];
                return (
                  <li key={a.id} className="p-4">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="flex min-w-0 items-start gap-3">
                        <PlatformMark platform={a.platform} size={20} />
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-[13px] font-semibold">{a.display_name || a.platform}</span>
                            <StatusChip status={a.connection_status} />
                            <span className="chip">{a.capability_status}</span>
                          </div>
                          <div className="mt-0.5 text-[11px] faint">
                            {a.platform} · account id {a.platform_account_id} · {a.account_type || "creator account"}
                          </div>
                          <div className="mt-2 flex flex-wrap items-center gap-1.5">
                            {(a.granted_scopes || []).map((s: string) => <span key={s} className="chip">{s.split("/").pop()}</span>)}
                          </div>
                          <div className="mt-2 flex flex-wrap gap-3 text-[10.5px] faint">
                            <span>token expires: {a.token_expires_at ? new Date(a.token_expires_at).toLocaleString() : "not reported"}</span>
                            {h && <span>health: {h.connection_status} · auth {h.authorization}</span>}
                          </div>
                          {a.last_error && <div className="mt-1.5 text-[11px]" style={{ color: "var(--danger)" }}>{a.last_error}</div>}
                        </div>
                      </div>
                      <div className="flex gap-2">
                        <button className="btn btn-sm" type="button" disabled={busy === a.id} onClick={() => void checkHealth(a.id)}>Check health</button>
                        <button className="btn btn-sm" type="button" disabled={busy === a.id} onClick={() => void disconnect(a.id)}>Disconnect</button>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>
      </section>

      <Card>
        <CardHeader title="How publishing authorization works" subtitle="No upload runs without these checks" />
        <div className="grid gap-3 p-4 text-[12px] sm:grid-cols-3">
          {[
            ["1. Boss approval", "A publishing approval must be approved in the approval centre."],
            ["2. Release clearance", "Release clearance and the moderation gate must allow the asset checksum."],
            ["3. Stored result", "A post is marked published only when a platform result is stored."],
          ].map(([t, d]) => (
            <div key={t} className="rounded-xl border px-3.5 py-3" style={{ borderColor: "var(--border)" }}>
              <div className="font-medium">{t}</div>
              <div className="mt-1 muted">{d}</div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
