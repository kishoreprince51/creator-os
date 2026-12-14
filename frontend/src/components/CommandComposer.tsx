"use client";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { IconPlay, IconSpark } from "@/components/icons";
import { Spinner } from "@/components/ui";

const EXAMPLES = [
  "Create a 60 second Hindi Reel about AI for small business",
  "Generate three YouTube Shorts about space exploration",
  "Create an educational video about personal finance for YouTube",
  "Research trending AI topics and prepare a documentary montage",
];

export function CommandComposer({ compact = false }: { compact?: boolean }) {
  const router = useRouter();
  const [instruction, setInstruction] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [caps, setCaps] = useState<any>(null);
  const area = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    api.workflows.capabilities().then(setCaps).catch(() => setCaps(null));
  }, []);

  async function run() {
    if (!instruction.trim() || busy) return;
    setBusy(true);
    setError("");
    try {
      const wf = await api.workflows.create(instruction.trim());
      router.push(`/workflows?run=${wf.id}`);
    } catch (e: any) {
      setError(String(e?.message || e).slice(0, 400));
      setBusy(false);
    }
  }

  const capsList = caps ? [
    ["Local LLM", caps.llm?.available, caps.llm?.model],
    ["Text to speech", caps.tts?.available, caps.tts?.provider],
    ["FFmpeg", caps.ffmpeg?.available, "render"],
    ["Whisper", caps.whisper?.available, "subtitles"],
  ] as const : [];

  return (
    <div className="card overflow-hidden">
      <div className="flex items-center gap-2 border-b px-4 py-2.5" style={{ borderColor: "var(--border)" }}>
        <IconSpark className="h-4 w-4" style={{ color: "var(--accent)" }} />
        <span className="text-[12px] font-semibold">Boss command</span>
        <span className="ml-auto text-[11px] faint">The Manager plans and runs the pipeline</span>
      </div>
      <div className="p-4">
        <textarea
          ref={area}
          className="textarea min-h-[74px] resize-y text-[13.5px] leading-relaxed"
          placeholder="Tell CreatorOS what to make. For example: Create a 60 second Hindi Reel about AI for small business and prepare it for Instagram and YouTube."
          value={instruction}
          onChange={(e) => setInstruction(e.target.value)}
          onKeyDown={(e) => {
            if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); void run(); }
          }}
          rows={compact ? 2 : 3}
          aria-label="Boss command"
        />
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button className="btn btn-primary" onClick={() => void run()} disabled={busy || !instruction.trim()} type="button">
            {busy ? <Spinner /> : <IconPlay className="h-3.5 w-3.5" />}
            {busy ? "Starting…" : "Run full workflow"}
          </button>
          <span className="text-[11px] faint"><span className="kbd">Ctrl</span> + <span className="kbd">Enter</span></span>
          <div className="ml-auto flex flex-wrap gap-1.5">
            {capsList.map(([label, ok, detail]) => (
              <span key={label} className={`chip ${ok ? "chip-ok" : "chip-warn"}`} title={String(detail || "")}>
                {label}: {ok ? "ready" : "missing"}
              </span>
            ))}
          </div>
        </div>
        {error && <p className="mt-2 text-[11.5px]" style={{ color: "var(--danger)" }}>{error}</p>}
        {!compact && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {EXAMPLES.map((ex) => (
              <button key={ex} type="button" className="chip hover:opacity-80" onClick={() => setInstruction(ex)}>{ex}</button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
