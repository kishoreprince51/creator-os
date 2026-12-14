"use client";
import { ReactNode } from "react";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`card ${className}`}>{children}</section>;
}

export function CardHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <header className="flex items-start justify-between gap-3 border-b px-5 py-4" style={{ borderColor: "var(--border)" }}>
      <div>
        <h2 className="text-[13.5px] font-semibold tracking-tight">{title}</h2>
        {subtitle && <p className="mt-0.5 text-xs muted">{subtitle}</p>}
      </div>
      {action}
    </header>
  );
}

export function Stat({ label, value, hint, tone = "default" }: {
  label: string; value: ReactNode; hint?: string; tone?: "default" | "ok" | "warn" | "danger";
}) {
  const color = tone === "ok" ? "var(--ok)" : tone === "warn" ? "var(--warn)" : tone === "danger" ? "var(--danger)" : "var(--text)";
  return (
    <div className="card px-4 py-3.5">
      <div className="text-[11px] font-medium uppercase tracking-wide faint">{label}</div>
      <div className="mt-1 text-[22px] font-semibold leading-none" style={{ color }}>{value}</div>
      {hint && <div className="mt-1.5 text-[11px] muted truncate">{hint}</div>}
    </div>
  );
}

const STATUS_TONES: Record<string, string> = {
  SUCCEEDED: "chip-ok", COMPLETED: "chip-ok", ACTIVE: "chip-ok", CONNECTED: "chip-ok",
  PUBLISHED: "chip-ok", PASS: "chip-ok", APPROVED: "chip-ok", HEALTHY: "chip-ok",
  RUNNING: "chip-info", PLANNING: "chip-info", PUBLISHING: "chip-info", UPLOADING: "chip-info",
  WAITING_FOR_APPROVAL: "chip-warn", PENDING: "chip-warn", BLOCKED: "chip-warn",
  NOT_CONFIGURED: "chip-warn", INACTIVE: "chip", PAUSED: "chip-warn", DEGRADED: "chip-warn",
  FAILED: "chip-danger", CANCELLED: "chip-danger", REJECTED: "chip-danger",
  FLAG_FOR_REVIEW: "chip-danger", DISCONNECTED: "chip-danger",
};

export function StatusChip({ status, label }: { status?: string | null; label?: string }) {
  const s = (status || "UNKNOWN").toUpperCase();
  return <span className={`chip ${STATUS_TONES[s] || "chip"}`}>{label || s.replaceAll("_", " ")}</span>;
}

export function Empty({ title, hint, action }: { title: string; hint?: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-6 py-10 text-center">
      <div className="text-sm font-medium">{title}</div>
      {hint && <div className="max-w-md text-xs muted">{hint}</div>}
      {action}
    </div>
  );
}

export function Spinner({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg className={`animate-spin ${className}`} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity=".25" strokeWidth="3" />
      <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

export function Progress({ value, tone = "var(--accent)" }: { value: number; tone?: string }) {
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full" style={{ background: "var(--surface-3)" }}>
      <div className="h-full rounded-full transition-all" style={{ width: `${Math.max(0, Math.min(100, value))}%`, background: tone }} />
    </div>
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 px-5 py-6 text-xs muted"><Spinner /> {label}…</div>
  );
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="m-4 flex flex-wrap items-center justify-between gap-3 rounded-xl px-4 py-3 text-xs"
      style={{ background: "var(--danger-soft)", color: "var(--danger)" }}>
      <span className="max-w-xl break-words">{message}</span>
      {onRetry && <button className="btn btn-sm" type="button" onClick={onRetry}>Retry</button>}
    </div>
  );
}

export function PageHeader({ title, subtitle, children }: { title: string; subtitle?: string; children?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-[13px] muted">{subtitle}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  );
}

export function timeAgo(iso?: string | null): string {
  if (!iso) return "—";
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return "—";
  const s = Math.max(1, Math.floor((Date.now() - t) / 1000));
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}
