// What the report pages share (OMNI-1305): the wording of a report's event, footage and status, the look of
// the controls, and the times. Not a route: only `page.tsx` files are.

import type { ReportStatus, ReportSummary } from "@/lib/api-client";

export const CONTROL =
  "h-9 rounded-md border border-ns-line-strong bg-ns-ground px-2.5 text-sm text-ns-text outline-none [color-scheme:dark] focus-visible:ring-2 focus-visible:ring-ns-accent";
export const BUTTON =
  "inline-flex h-9 items-center rounded-md border border-ns-line-strong px-3.5 text-sm text-ns-soft no-underline outline-none transition hover:bg-ns-raised hover:text-ns-text focus-visible:ring-2 focus-visible:ring-ns-accent disabled:opacity-50";
export const PRIMARY =
  "inline-flex h-9 items-center rounded-md bg-ns-accent px-3.5 text-sm font-medium text-ns-accent-ink no-underline outline-none transition hover:bg-ns-accent-hover focus-visible:ring-2 focus-visible:ring-ns-accent focus-visible:ring-offset-2 focus-visible:ring-offset-ns-ground disabled:opacity-50";
export const PAGE =
  "min-h-full space-y-5 bg-ns-ground px-8 pt-7 pb-10 font-console text-[15px] leading-normal text-ns-text tabular-nums [color-scheme:dark]";

export const RUNNING: ReportStatus[] = ["queued", "gathering_evidence", "writing"];

export const STATUS: Record<ReportStatus, { label: string; pill: string }> = {
  queued: { label: "Waiting", pill: "bg-ns-raised text-ns-soft" },
  gathering_evidence: { label: "Gathering evidence", pill: "bg-ns-attention/15 text-ns-attention" },
  writing: { label: "Writing", pill: "bg-ns-attention/15 text-ns-attention" },
  done: { label: "Ready", pill: "bg-ns-live/15 text-ns-live" },
  failed: { label: "Failed", pill: "bg-ns-fault/15 text-ns-fault" },
};

export function StatusPill({ status }: { status: ReportStatus }) {
  const s = STATUS[status];
  return <span className={`rounded-full px-2 py-px text-xs font-medium ${s.pill}`}>{s.label}</span>;
}

export const exact = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});
const wallClock = new Intl.DateTimeFormat(undefined, {
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hourCycle: "h23",
});

// The alert's event in words: "Crime" for the forecaster's "Event coming: crime", a rule's name as it is.
export function eventName(eventType: string): string {
  const coming = eventType.match(/^Event coming:\s*(.+)$/i);
  const text = coming ? coming[1] : eventType;
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function footageName(report: Pick<ReportSummary, "camera_id" | "camera_name" | "video_id" | "video_name">): string {
  if (report.video_id !== null) return report.video_name ?? `Video ${report.video_id}`;
  return report.camera_name ?? `Camera ${report.camera_id}`;
}

// A headline without its citation groups, for the list: "A car stops. [C3@14:05:02]" → "A car stops.".
export function plainHeadline(headline: string): string {
  return headline.replace(/\s*\[[^\]]*\]/g, "").trim();
}

// A moment of the footage: a live frame's Unix time as a wall clock, a video's seconds as m:ss.s.
export function moment(seconds: number, onVideo: boolean): string {
  if (!onVideo) return wallClock.format(new Date(seconds * 1000));
  const tenths = Math.round(seconds * 10);
  const minutes = Math.floor(tenths / 600);
  const rest = (tenths % 600) / 10;
  return `${minutes}:${rest.toFixed(1).padStart(4, "0")}`;
}

// "just now", "4 min ago", "3 h ago", "2 days ago".
export function ago(iso: string, now: number): string {
  const seconds = Math.max(0, (now - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86_400) return `${Math.floor(seconds / 3600)} h ago`;
  const days = Math.floor(seconds / 86_400);
  return days === 1 ? "yesterday" : `${days} days ago`;
}
