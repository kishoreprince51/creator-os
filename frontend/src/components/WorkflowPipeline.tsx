"use client";
import { Spinner } from "@/components/ui";
import { IconAlert, IconCheck, IconClock, IconPlay, IconX } from "@/components/icons";

type Stage = {
  id: string; key: string; name: string; agent_key?: string | null; status: string;
  progress?: number; error_code?: string | null; error_message?: string | null;
};

function StageIcon({ status }: { status: string }) {
  if (status === "SUCCEEDED") return <IconCheck className="h-4 w-4" style={{ color: "var(--ok)" }} />;
  if (status === "RUNNING") return <Spinner className="h-4 w-4" />;
  if (status === "BLOCKED") return <IconAlert className="h-4 w-4" style={{ color: "var(--warn)" }} />;
  if (status === "FAILED") return <IconX className="h-4 w-4" style={{ color: "var(--danger)" }} />;
  if (status === "CANCELLED") return <IconX className="h-4 w-4 faint" />;
  return <IconClock className="h-4 w-4 faint" />;
}

function ringColor(status: string): string {
  if (status === "SUCCEEDED") return "var(--ok)";
  if (status === "RUNNING") return "var(--accent)";
  if (status === "BLOCKED") return "var(--warn)";
  if (status === "FAILED") return "var(--danger)";
  return "var(--border-strong)";
}

function Node({ stage, index, active, onClick, compact }: {
  stage: Stage; index: number; active: boolean; onClick?: () => void; compact?: boolean;
}) {
  const status = stage.status;
  const clickable = Boolean(onClick);
  return (
    <button type="button" disabled={!clickable} onClick={onClick}
      className={`group flex items-center gap-3 rounded-xl border px-3 py-2.5 text-left transition-all ${compact ? "" : "sm:flex-col sm:items-start sm:px-3.5 sm:py-3"} ${clickable ? "hover:-translate-y-0.5 hover:shadow-md" : ""}`}
      style={{
        borderColor: active ? "var(--accent)" : status === "RUNNING" ? "var(--accent)" : "var(--border)",
        background: active ? "var(--accent-soft)" : status === "RUNNING" ? "color-mix(in srgb, var(--accent-soft) 55%, var(--surface))" : "var(--surface)",
        boxShadow: status === "RUNNING" ? "0 0 0 3px color-mix(in srgb, var(--accent) 14%, transparent)" : undefined,
        minWidth: compact ? 0 : 118,
      }}
      aria-label={`${stage.name}: ${status}`}>
      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border-2"
        style={{ borderColor: ringColor(status), background: "var(--surface)" }}>
        <StageIcon status={status} />
      </span>
      <span className="min-w-0">
        <span className="block truncate text-[12.5px] font-semibold leading-tight">{stage.name}</span>
        <span className="mt-0.5 block truncate text-[10.5px] faint">
          {index + 1} · {status === "SUCCEEDED" ? "done" : status.toLowerCase().replaceAll("_", " ")}
          {stage.agent_key ? ` · ${stage.agent_key.replaceAll("_", " ")}` : ""}
        </span>
      </span>
    </button>
  );
}

export function WorkflowPipeline({ stages, selectedKey, onSelect }: {
  stages: Stage[]; selectedKey?: string | null; onSelect?: (key: string) => void;
}) {
  if (!stages?.length) return null;
  const done = stages.filter((s) => s.status === "SUCCEEDED").length;
  const pct = Math.round((done / stages.length) * 100);

  return (
    <div>
      <div className="hidden items-center gap-0 sm:flex">
        {stages.map((s, i) => (
          <div key={s.id} className="flex min-w-0 flex-1 items-center">
            <div className="min-w-0 flex-1">
              <Node stage={s} index={i} active={selectedKey === s.key} onClick={onSelect ? () => onSelect(s.key) : undefined} />
            </div>
            {i < stages.length - 1 && (
              <div className="mx-1 h-[2px] w-4 shrink-0 rounded-full xl:w-6"
                style={{ background: s.status === "SUCCEEDED" ? "var(--ok)" : "var(--border-strong)", opacity: s.status === "SUCCEEDED" ? 0.8 : 1 }} />
            )}
          </div>
        ))}
      </div>

      <ol className="relative space-y-2 sm:hidden">
        {stages.map((s, i) => (
          <li key={s.id} className="relative pl-6">
            {i < stages.length - 1 && (
              <span className="absolute left-[11px] top-9 h-[calc(100%-4px)] w-[2px]"
                style={{ background: s.status === "SUCCEEDED" ? "var(--ok)" : "var(--border-strong)" }} />
            )}
            <span className="absolute left-0 top-2.5 flex h-6 w-6 items-center justify-center rounded-full border-2"
              style={{ borderColor: ringColor(s.status), background: "var(--surface)" }}>
              <StageIcon status={s.status} />
            </span>
            <Node stage={s} index={i} active={selectedKey === s.key} onClick={onSelect ? () => onSelect(s.key) : undefined} compact />
          </li>
        ))}
      </ol>

      <div className="mt-4 flex items-center gap-3">
        <div className="h-1.5 flex-1 overflow-hidden rounded-full" style={{ background: "var(--surface-3)" }}>
          <div className="h-full rounded-full transition-all" style={{ width: `${pct}%`, background: "var(--accent)" }} />
        </div>
        <span className="text-[11px] faint">{done}/{stages.length} stages · {pct}%</span>
      </div>
    </div>
  );
}

export function stageTone(status: string): string {
  if (status === "SUCCEEDED") return "chip-ok";
  if (status === "RUNNING") return "chip-info";
  if (status === "BLOCKED") return "chip-warn";
  if (status === "FAILED") return "chip-danger";
  return "";
}
