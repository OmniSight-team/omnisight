"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import {
  ApiError,
  type Camera,
  type ReportFilters,
  type ReportStatus,
  type ReportSummary,
  listCameras,
  listReports,
} from "@/lib/api-client";

import { useAuth } from "@/lib/auth-context";

import { ManualIncidentForm } from "./manual-incident";
import { CONTROL, PAGE, RUNNING, STATUS, StatusPill, ago, eventName, exact, footageName, plainHeadline } from "./shared";

// The reports list (OMNI-1305, FR-7): every report generated, newest first, searchable by the day it was asked
// for and by camera. Refreshed every 3 s while one is still being written, so it turns "Ready" by itself. Operators
// and analysts can also ask for a report on a manual incident across a site's cameras (OMNI-1405).

const REPORTERS = new Set(["operator", "analyst"]);

const REFRESH_MS = 3_000;

// A day picked in the date input, as the start or the end of that day in the browser's time zone.
function dayBound(day: string, end: boolean): string {
  return new Date(`${day}T${end ? "23:59:59.999" : "00:00:00"}`).toISOString();
}

export default function ReportsPage() {
  const { user } = useAuth();
  const [reports, setReports] = useState<ReportSummary[] | null>(null);
  const [cameras, setCameras] = useState<Camera[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());

  const [cameraId, setCameraId] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [status, setStatus] = useState<ReportStatus | "">("");
  const filtered = cameraId !== "" || from !== "" || to !== "" || status !== "";

  const load = useCallback(() => {
    const filters: ReportFilters = {};
    if (cameraId) filters.camera_id = Number(cameraId);
    if (from) filters.from = dayBound(from, false);
    if (to) filters.to = dayBound(to, true);
    if (status) filters.status = status;
    listReports(filters)
      .then((rows) => {
        setReports(rows);
        setNow(Date.now());
        setError(null);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load the reports."));
  }, [cameraId, from, to, status]);

  useEffect(() => {
    load();
  }, [load]);

  const anyRunning = reports?.some((r) => RUNNING.includes(r.status)) ?? false;
  useEffect(() => {
    if (!anyRunning) return;
    const timer = window.setInterval(load, REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [anyRunning, load]);

  useEffect(() => {
    listCameras()
      .then(setCameras)
      .catch(() => {});
  }, []);

  function clearFilters() {
    setCameraId("");
    setFrom("");
    setTo("");
    setStatus("");
  }

  return (
    <main className={PAGE}>
      <div>
        <h1 className="text-2xl leading-tight font-semibold">Incident reports</h1>
        <p className="mt-1 text-ns-muted">
          Every report generated, newest first. A report is asked for on a confirmed alert, from the Alerts page, or on
          an incident you saw, below.
        </p>
      </div>

      {user !== null && REPORTERS.has(user.role) && <ManualIncidentForm />}

      <div className="flex flex-wrap items-center gap-x-5 gap-y-3 text-sm">
        <label className="flex items-center gap-2">
          <span className="text-ns-muted">Camera</span>
          <select value={cameraId} onChange={(event) => setCameraId(event.target.value)} className={CONTROL}>
            <option value="">All</option>
            {cameras.map((camera) => (
              <option key={camera.id} value={camera.id}>
                {camera.name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2">
          <span className="text-ns-muted">From</span>
          <input type="date" value={from} max={to || undefined} onChange={(event) => setFrom(event.target.value)} className={CONTROL} />
        </label>
        <label className="flex items-center gap-2">
          <span className="text-ns-muted">To</span>
          <input type="date" value={to} min={from || undefined} onChange={(event) => setTo(event.target.value)} className={CONTROL} />
        </label>
        <label className="flex items-center gap-2">
          <span className="text-ns-muted">Status</span>
          <select value={status} onChange={(event) => setStatus(event.target.value as ReportStatus | "")} className={CONTROL}>
            <option value="">All</option>
            {(Object.keys(STATUS) as ReportStatus[]).map((s) => (
              <option key={s} value={s}>
                {STATUS[s].label}
              </option>
            ))}
          </select>
        </label>
        {filtered && (
          <button
            type="button"
            onClick={clearFilters}
            className="rounded text-ns-accent outline-none hover:text-ns-accent-hover hover:underline focus-visible:ring-2 focus-visible:ring-ns-accent"
          >
            Clear filters
          </button>
        )}
      </div>

      {error && <p className="text-sm text-ns-fault">{error}</p>}
      {reports === null && !error && <p className="text-ns-muted">Loading reports…</p>}

      {reports && reports.length > 0 && (
        <ul className="divide-y divide-ns-line overflow-hidden rounded-lg border border-ns-line bg-ns-panel">
          {reports.map((report) => (
            <li key={report.id}>
              <Link
                href={`/reports/${report.id}`}
                className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-ns-text no-underline outline-none transition hover:bg-ns-raised/60 focus-visible:ring-2 focus-visible:ring-ns-accent focus-visible:ring-inset"
              >
                <span className="min-w-0 flex-[1_1_260px]">
                  <span className="font-medium">{eventName(report.event_type)}</span>
                  <span className="text-ns-muted">
                    {" "}
                    · {report.site_name ? `Site ${report.site_name}` : report.video_id !== null ? "Video" : "Camera"} ·{" "}
                    {footageName(report)}
                  </span>
                  {report.headline && (
                    <span className="mt-0.5 block text-sm text-ns-soft">{plainHeadline(report.headline)}</span>
                  )}
                </span>
                <StatusPill status={report.status} />
                <span className="text-sm text-ns-muted">{report.generated_by_email ?? "a former user"}</span>
                <time
                  dateTime={report.created_at}
                  title={exact.format(new Date(report.created_at))}
                  className="ml-auto text-sm text-ns-muted"
                >
                  {ago(report.created_at, now)}
                </time>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {reports && reports.length === 0 && (
        <div className="rounded-lg border border-ns-line bg-ns-panel px-5 py-10 text-center">
          <p className="font-medium">No reports {filtered ? "match these filters" : "yet"}</p>
          <p className="mt-1 text-sm text-ns-muted">
            {filtered ? "Try another camera or day." : "Confirm an alert, then choose Generate report on it."}
          </p>
        </div>
      )}
    </main>
  );
}
