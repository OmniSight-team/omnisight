"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import {
  type Alert,
  type AlertFilters,
  type AlertSeverity,
  type AlertSource,
  type AlertStatus,
  ApiError,
  type Assignee,
  type Camera,
  type CameraDomain,
  SETTING_LABELS,
  announceAlertsChanged,
  assignAlert,
  fetchFrameImage,
  generateReport,
  getUnreadAlerts,
  listAlerts,
  listAssignees,
  listCameras,
  reviewAlert,
} from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";

// The Alerts page (OMNI-909, FR-6, FR-9), in the "Night shift" look. Each alert reads as one line of
// plain language: what is coming or what happened, where, how long ago, how serious. The model's
// numbers are kept on hover. Operators and analysts confirm or dismiss in one click and assign to a
// colleague (NFR-7: the API refuses anyone else). A video alert opens the player at that second; a
// camera keeps frames, not a recording (K-29), so a camera alert opens its stored frame here, as
// search does. Refreshed every 2 s while the tab is visible (OMNI-919: a replay's alert shows within about 2 s).

const REFRESH_MS = 2_000;
const REVIEWERS = new Set(["operator", "analyst"]);

const SEVERITY: Record<AlertSeverity, { label: string; stripe: string; pill: string }> = {
  high: { label: "High", stripe: "bg-ns-fault", pill: "bg-ns-fault/15 text-ns-fault" },
  medium: { label: "Medium", stripe: "bg-ns-attention", pill: "bg-ns-attention/15 text-ns-attention" },
  low: { label: "Low", stripe: "bg-ns-muted", pill: "bg-ns-raised text-ns-soft" },
};
const STATUS_TABS: { value: AlertStatus | ""; label: string }[] = [
  { value: "new", label: "To review" },
  { value: "confirmed", label: "Confirmed" },
  { value: "dismissed", label: "Dismissed" },
  { value: "", label: "All" },
];

const CONTROL =
  "h-9 rounded-md border border-ns-line-strong bg-ns-ground px-2.5 text-sm text-ns-text outline-none [color-scheme:dark] focus-visible:ring-2 focus-visible:ring-ns-accent";
const BUTTON =
  "inline-flex h-9 items-center rounded-md border border-ns-line-strong px-3.5 text-sm text-ns-soft no-underline outline-none transition hover:bg-ns-raised hover:text-ns-text focus-visible:ring-2 focus-visible:ring-ns-accent disabled:opacity-50";
const CONFIRM =
  "h-9 rounded-md bg-ns-accent px-3.5 text-sm font-medium text-ns-accent-ink outline-none transition hover:bg-ns-accent-hover focus-visible:ring-2 focus-visible:ring-ns-accent focus-visible:ring-offset-2 focus-visible:ring-offset-ns-ground disabled:opacity-50";

const exact = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hourCycle: "h23",
});
const clock = new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" });

// "just now", "4 min ago", "3 h ago", "2 days ago".
function ago(iso: string, now: number): string {
  const seconds = Math.max(0, (now - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86_400) return `${Math.floor(seconds / 3600)} h ago`;
  const days = Math.floor(seconds / 86_400);
  return days === 1 ? "yesterday" : `${days} days ago`;
}

function videoSecond(seconds: number): string {
  const whole = Math.floor(seconds);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

// What the alert says, in words: the rule's name, or "A crime may be coming" for the forecaster.
function headline(alert: Alert): string {
  if (alert.source === "model") {
    const domain = alert.event_type.split(":")[1]?.trim();
    return domain ? `A ${domain} may be coming` : alert.event_type;
  }
  return alert.event_type.charAt(0).toUpperCase() + alert.event_type.slice(1);
}

// Where: the camera, or the video and the second in it.
function where(alert: Alert): { kind: string; name: string; moment: string | null } {
  if (alert.video_id !== null) {
    return {
      kind: "Video",
      name: alert.video_name ?? `Video ${alert.video_id}`,
      moment: alert.timestamp_s !== null ? `at ${videoSecond(alert.timestamp_s)}` : null,
    };
  }
  return {
    kind: "Camera",
    name: alert.camera_name ?? `Camera ${alert.camera_id}`,
    moment: alert.timestamp_s !== null ? `at ${clock.format(new Date(alert.timestamp_s * 1000))}` : null,
  };
}

// Why, in words, for a rule alert. A forecaster alert shows ForecastLine instead.
function why(alert: Alert): string | null {
  return alert.source === "model" ? null : alert.reasoning;
}

// The forecaster's threshold θ is in the reasoning the scorer wrote ("… ≥ θ 0.6281, Δt 12.3 s (run)").
function thetaOf(alert: Alert): number | null {
  const found = alert.reasoning?.match(/θ\s*([0-9.]+)/);
  return found ? Number(found[1]) : null;
}

// OMNI-912: "expected in about N s" (an estimate: the model's Δt is not better than the mean, X22) and the score
// as a bar with a tick at θ. The raw numbers are on hover.
function ForecastLine({ alert }: { alert: Alert }) {
  if (alert.confidence === null) return null;
  const theta = thetaOf(alert);
  const score = Math.min(1, Math.max(0, alert.confidence));
  const seconds = alert.expected_in_s !== null ? Math.max(1, Math.round(alert.expected_in_s)) : null;
  return (
    <div className="space-y-1.5" title={alert.reasoning ?? undefined}>
      <p className="text-[13px] text-ns-soft">
        {seconds !== null ? (
          <>
            Expected in about {seconds} s <span className="text-ns-muted">(estimate)</span>
          </>
        ) : (
          <span className="text-ns-muted">No time estimate</span>
        )}
      </p>
      <div className="flex items-center gap-2 text-[13px] text-ns-muted">
        <span>Score</span>
        <div
          role="meter"
          aria-label="Forecaster score"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(score * 100)}
          className="relative h-2 w-40 rounded-full bg-ns-raised"
        >
          <div className="h-full rounded-full bg-ns-attention" style={{ width: `${score * 100}%` }} />
          {theta !== null && (
            <span
              aria-hidden="true"
              className="absolute -top-0.5 h-3 w-0.5 bg-ns-text"
              style={{ left: `${Math.min(1, theta) * 100}%` }}
            />
          )}
        </div>
        <span>
          {Math.round(score * 100)}%{theta !== null && ` · threshold ${Math.round(theta * 100)}%`}
        </span>
      </div>
    </div>
  );
}

function message(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}

function useDocumentVisible(): boolean {
  const [visible, setVisible] = useState(true);
  useEffect(() => {
    const update = () => setVisible(document.visibilityState === "visible");
    update();
    document.addEventListener("visibilitychange", update);
    return () => document.removeEventListener("visibilitychange", update);
  }, []);
  return visible;
}

function FilterSelect<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T | "";
  options: { value: T; label: string }[];
  onChange: (value: T | "") => void;
}) {
  return (
    <label className="flex items-center gap-2">
      <span className="text-ns-muted">{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value as T | "")} className={CONTROL}>
        <option value="">All</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

function Thumb({ alert, onOpenFrame }: { alert: Alert; onOpenFrame: (alert: Alert) => void }) {
  const place = where(alert);
  const picture = (
    <>
      {alert.thumb_url ? (
        // A thumbnail nginx serves straight off the volume (OMNI-307).
        // eslint-disable-next-line @next/next/no-img-element
        <img src={alert.thumb_url} alt="" className="block aspect-video w-full object-cover transition group-hover:opacity-80" />
      ) : (
        <span className="flex aspect-video w-full items-center justify-center text-xs text-ns-muted">No picture</span>
      )}
      {place.moment && (
        <span className="absolute right-1.5 bottom-1.5 rounded bg-[#0c0f13]/85 px-1.5 py-px text-xs font-medium text-ns-text">
          {place.moment.replace("at ", "")}
        </span>
      )}
    </>
  );
  const frame = "group relative block w-44 shrink-0 overflow-hidden rounded-md border border-ns-line bg-black";
  const focus = "outline-none focus-visible:ring-2 focus-visible:ring-ns-accent";
  if (alert.video_id !== null && alert.timestamp_s !== null) {
    return (
      <Link href={`/videos/${alert.video_id}?t=${alert.timestamp_s}`} className={`${frame} ${focus}`} title="Open the video at this moment">
        {picture}
      </Link>
    );
  }
  if (alert.frame_url) {
    return (
      <button type="button" onClick={() => onOpenFrame(alert)} className={`${frame} ${focus}`} title="Open this frame">
        {picture}
      </button>
    );
  }
  return <span className={frame}>{picture}</span>;
}

function AlertCard({
  alert,
  now,
  canReview,
  assignees,
  busy,
  onReview,
  onAssign,
  onOpenFrame,
  onGenerate,
}: {
  alert: Alert;
  now: number;
  canReview: boolean;
  assignees: Assignee[];
  busy: boolean;
  onReview: (alert: Alert, outcome: "confirm" | "dismiss") => void;
  onAssign: (alert: Alert, userId: number) => void;
  onOpenFrame: (alert: Alert) => void;
  onGenerate: (alert: Alert) => void;
}) {
  const open = alert.status === "new";
  const severity = SEVERITY[alert.severity];
  const place = where(alert);
  const reason = why(alert);
  const openFootage =
    alert.video_id !== null && alert.timestamp_s !== null ? (
      <Link href={`/videos/${alert.video_id}?t=${alert.timestamp_s}`} className={BUTTON}>
        Open video
      </Link>
    ) : alert.frame_url ? (
      <button type="button" onClick={() => onOpenFrame(alert)} className={BUTTON}>
        Open frame
      </button>
    ) : null;

  return (
    <li className={`relative flex overflow-hidden rounded-lg border border-ns-line bg-ns-panel ${open ? "" : "opacity-75"}`}>
      <span aria-hidden="true" className={`w-1 shrink-0 ${severity.stripe}`} />
      <div className="flex min-w-0 flex-1 flex-wrap items-start gap-4 p-4">
        <Thumb alert={alert} onOpenFrame={onOpenFrame} />

        <div className="min-w-0 flex-[1_1_280px] space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-semibold">{headline(alert)}</h2>
            <span className={`rounded-full px-2 py-px text-xs font-medium ${severity.pill}`}>{severity.label}</span>
            <span className="rounded-full border border-ns-line px-2 py-px text-xs text-ns-muted">
              {alert.source === "model" ? "Forecaster" : "Rule"}
            </span>
            {alert.domain && (
              <span className="rounded-full border border-ns-line px-2 py-px text-xs text-ns-muted" title="The setting this alert came from">
                {SETTING_LABELS[alert.domain]}
              </span>
            )}
          </div>
          <p className="text-ns-soft">
            <span className="text-ns-muted">{place.kind} · </span>
            {place.name}
            {place.moment && <span className="text-ns-muted"> {place.moment}</span>}
          </p>
          {alert.source === "model" && <ForecastLine alert={alert} />}
          {reason && (
            <p className="text-[13px] text-ns-muted" title={alert.reasoning ?? undefined}>
              {reason}
            </p>
          )}
          {!open && alert.reviewed_at && (
            <p className="text-[13px] text-ns-muted">
              {alert.status === "confirmed" ? "Confirmed" : "Dismissed"} by {alert.reviewed_by_email ?? "a former user"},{" "}
              {ago(alert.reviewed_at, now)}
            </p>
          )}
          {open && alert.assigned_to_email && (
            <p className="text-[13px] text-ns-accent">Assigned to {alert.assigned_to_email}</p>
          )}
        </div>

        <div className="ml-auto flex flex-col items-end gap-3 text-right">
          <time dateTime={alert.raised_at} title={exact.format(new Date(alert.raised_at))} className="text-sm text-ns-muted">
            {ago(alert.raised_at, now)}
          </time>
          <div className="flex flex-wrap justify-end gap-2">
            {open && canReview && (
              <>
                <button type="button" disabled={busy} onClick={() => onReview(alert, "confirm")} className={CONFIRM}>
                  Confirm
                </button>
                <button type="button" disabled={busy} onClick={() => onReview(alert, "dismiss")} className={BUTTON}>
                  Dismiss
                </button>
              </>
            )}
            {/* OMNI-1305: a confirmed alert gets an incident report (FR-7); asking again opens the same one. */}
            {alert.status === "confirmed" && canReview && (
              <button type="button" disabled={busy} onClick={() => onGenerate(alert)} className={CONFIRM}>
                Generate report
              </button>
            )}
            {openFootage}
          </div>
          {open && canReview && assignees.length > 0 && (
            <select
              aria-label="Assign to a colleague"
              disabled={busy}
              value={alert.assigned_to ?? ""}
              onChange={(event) => event.target.value && onAssign(alert, Number(event.target.value))}
              className={CONTROL}
            >
              <option value="">Assign to…</option>
              {assignees.map((person) => (
                <option key={person.id} value={person.id}>
                  {person.email}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>
    </li>
  );
}

export default function AlertsPage() {
  const { user } = useAuth();
  const router = useRouter();
  const canReview = user !== null && REVIEWERS.has(user.role);
  const visible = useDocumentVisible();

  const [alerts, setAlerts] = useState<Alert[] | null>(null);
  const [unread, setUnread] = useState<number | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [cameras, setCameras] = useState<Camera[]>([]);
  const [assignees, setAssignees] = useState<Assignee[]>([]);

  const [status, setStatus] = useState<AlertStatus | "">("new");
  const [cameraId, setCameraId] = useState("");
  const [severity, setSeverity] = useState<AlertSeverity | "">("");
  const [source, setSource] = useState<AlertSource | "">("");
  const [setting, setSetting] = useState<CameraDomain | "">("");
  const [sort, setSort] = useState<"newest" | "soonest">("newest");
  const filtered = cameraId !== "" || severity !== "" || source !== "" || setting !== "";

  const [opened, setOpened] = useState<Alert | null>(null);
  const [frameSrc, setFrameSrc] = useState<string | null>(null);
  const [frameError, setFrameError] = useState<string | null>(null);

  const load = useCallback(() => {
    const filters: AlertFilters = {};
    if (status) filters.status = status;
    if (cameraId) filters.camera_id = Number(cameraId);
    if (severity) filters.severity = severity;
    if (source) filters.source = source;
    if (setting) filters.domain = setting;
    filters.sort = sort;
    listAlerts(filters)
      .then((rows) => {
        setAlerts(rows);
        setNow(Date.now());
        setError(null);
      })
      .catch((err) => setError(message(err, "Could not load the alerts.")));
    getUnreadAlerts()
      .then(setUnread)
      .catch(() => {});
  }, [status, cameraId, severity, source, setting, sort]);

  useEffect(() => {
    if (!visible) return;
    load();
    const timer = window.setInterval(load, REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [load, visible]);

  useEffect(() => {
    // Cameras for the filter; assignees only for those who can assign. Neither is needed to read.
    listCameras().then(setCameras).catch(() => {});
    if (canReview) listAssignees().then(setAssignees).catch(() => {});
  }, [canReview]);

  async function act(alert: Alert, run: () => Promise<Alert>) {
    setBusyId(alert.id);
    setActionError(null);
    try {
      const updated = await run();
      // Reviewed alerts leave the "To review" list at once; anything else is updated in place.
      setAlerts((rows) =>
        rows
          ?.map((row) => (row.id === updated.id ? updated : row))
          .filter((row) => status === "" || row.status === status) ?? rows,
      );
      announceAlertsChanged();
      load();
    } catch (err) {
      setActionError(message(err, "That did not go through."));
      load();
    } finally {
      setBusyId(null);
    }
  }

  async function generate(alert: Alert) {
    setBusyId(alert.id);
    setActionError(null);
    try {
      const { report_id } = await generateReport(alert.id);
      router.push(`/reports/${report_id}`);
    } catch (err) {
      setActionError(message(err, "The report could not be started."));
      setBusyId(null);
    }
  }

  function openFrame(alert: Alert) {
    if (!alert.frame_url) return;
    if (frameSrc) URL.revokeObjectURL(frameSrc);
    setOpened(alert);
    setFrameSrc(null);
    setFrameError(null);
    fetchFrameImage(alert.frame_url)
      .then((blob) => setFrameSrc(URL.createObjectURL(blob)))
      .catch(() => setFrameError("Could not load this frame."));
  }

  function closeFrame() {
    if (frameSrc) URL.revokeObjectURL(frameSrc);
    setOpened(null);
    setFrameSrc(null);
  }

  function clearFilters() {
    setCameraId("");
    setSeverity("");
    setSource("");
    setSetting("");
  }

  return (
    <main className="min-h-full space-y-5 bg-ns-ground px-8 pt-7 pb-10 font-console text-[15px] leading-normal text-ns-text tabular-nums [color-scheme:dark]">
      <div>
        <h1 className="text-2xl leading-tight font-semibold">Alerts</h1>
        <p className="mt-1 text-ns-muted">
          {unread === null
            ? "What the rules and the forecaster flagged, newest first."
            : unread === 0
              ? "Nothing is waiting for a review."
              : `${unread} ${unread === 1 ? "alert is" : "alerts are"} waiting for a review.`}
          {!canReview && " Operators and analysts review them; you can look and open the footage."}
        </p>
      </div>

      {opened && (
        <div className="space-y-3">
          <div className="relative overflow-hidden rounded-lg border border-ns-line bg-black">
            {frameSrc && (
              // An object URL from an authenticated fetch.
              // eslint-disable-next-line @next/next/no-img-element
              <img src={frameSrc} alt={`Frame of ${where(opened).name}`} className="block aspect-video w-full object-contain" />
            )}
            {frameError && <p className="p-6 text-sm text-ns-fault">{frameError}</p>}
            <span className="absolute top-3 left-3 rounded bg-[#0c0f13]/85 px-2 py-1 text-[13px] font-medium text-ns-text">
              {headline(opened)} · {where(opened).name} {where(opened).moment}
            </span>
          </div>
          <button type="button" onClick={closeFrame} className={BUTTON}>
            Back to alerts
          </button>
        </div>
      )}

      <div className={opened ? "hidden" : "space-y-4"}>
        <div role="tablist" aria-label="Status" className="flex flex-wrap gap-1 border-b border-ns-line">
          {STATUS_TABS.map((tab) => {
            const on = status === tab.value;
            return (
              <button
                key={tab.label}
                type="button"
                role="tab"
                aria-selected={on}
                onClick={() => setStatus(tab.value)}
                className={`-mb-px flex items-center gap-2 border-b-2 px-3.5 py-2 text-sm outline-none transition focus-visible:ring-2 focus-visible:ring-ns-accent ${
                  on ? "border-ns-accent font-medium text-ns-text" : "border-transparent text-ns-muted hover:text-ns-text"
                }`}
              >
                {tab.label}
                {tab.value === "new" && unread !== null && unread > 0 && (
                  <span className="rounded-full bg-ns-accent px-1.5 text-xs leading-5 font-medium text-ns-accent-ink">
                    {unread}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-x-5 gap-y-3 text-sm">
          <FilterSelect
            label="Camera"
            value={cameraId}
            onChange={setCameraId}
            options={cameras.map((camera) => ({ value: String(camera.id), label: camera.name }))}
          />
          <FilterSelect
            label="Severity"
            value={severity}
            onChange={setSeverity}
            options={[
              { value: "high", label: "High" },
              { value: "medium", label: "Medium" },
              { value: "low", label: "Low" },
            ]}
          />
          <FilterSelect
            label="Source"
            value={source}
            onChange={setSource}
            options={[
              { value: "model", label: "Forecaster" },
              { value: "rule", label: "Rules" },
            ]}
          />
          <FilterSelect
            label="Setting"
            value={setting}
            onChange={setSetting}
            options={(Object.keys(SETTING_LABELS) as CameraDomain[]).map((d) => ({ value: d, label: SETTING_LABELS[d] }))}
          />
          <label className="flex items-center gap-2">
            <span className="text-ns-muted">Sort</span>
            <select value={sort} onChange={(event) => setSort(event.target.value as "newest" | "soonest")} className={CONTROL}>
              <option value="newest">Newest</option>
              <option value="soonest">Soonest expected</option>
            </select>
          </label>
          {filtered && (
            <button type="button" onClick={clearFilters} className="rounded text-ns-accent outline-none hover:text-ns-accent-hover hover:underline focus-visible:ring-2 focus-visible:ring-ns-accent">
              Clear filters
            </button>
          )}
        </div>

        {error && <p className="text-sm text-ns-fault">{error}</p>}
        {actionError && (
          <p role="alert" className="text-sm text-ns-fault">
            {actionError}
          </p>
        )}

        {alerts && alerts.length > 0 && (
          <ul className="space-y-3">
            {alerts.map((alert) => (
              <AlertCard
                key={alert.id}
                alert={alert}
                now={now}
                canReview={canReview}
                assignees={assignees}
                busy={busyId === alert.id}
                onReview={(a, outcome) => void act(a, () => reviewAlert(a.id, outcome))}
                onAssign={(a, userId) => void act(a, () => assignAlert(a.id, userId))}
                onOpenFrame={openFrame}
                onGenerate={(a) => void generate(a)}
              />
            ))}
          </ul>
        )}
        {alerts && alerts.length === 0 && (
          <div className="rounded-lg border border-ns-line bg-ns-panel px-5 py-10 text-center">
            <p className="font-medium">{status === "new" && !filtered ? "All caught up" : "No alerts here"}</p>
            <p className="mt-1 text-sm text-ns-muted">
              {status === "new" && !filtered ? "Nothing is waiting for a review." : "Nothing matches these filters."}
            </p>
          </div>
        )}
        {alerts === null && !error && <p className="text-ns-muted">Loading alerts…</p>}
      </div>
    </main>
  );
}
