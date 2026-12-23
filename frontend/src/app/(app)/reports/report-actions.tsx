"use client";

// Edit, finalise and download a report (OMNI-1403, D-75). Operators and analysts edit the text (headline, opening,
// each timeline line) and save as often as they like, then finalise it: from then on it is read-only. The model's
// text is kept beside the edit. Everyone who may read a report downloads its PDF, made by the server.

import { useState } from "react";

import { ApiError, type Report, editReport, fetchReportPdf, finaliseReport } from "@/lib/api-client";

import { BUTTON, CONTROL, PRIMARY, exact, moment } from "./shared";

const FIELD = `${CONTROL} h-auto w-full py-2 leading-snug`;

// The text as it reads now (the edit if there is one), as the editor starts from.
function current(report: Report): { headline: string; opening: string; timeline: string[] } {
  const g = report.generation ?? {};
  const join = (sentences: { text: string }[] | undefined) => (sentences ?? []).map((s) => s.text).join(" ");
  if (report.edited) {
    return {
      headline: join(report.edited.headline),
      opening: join(report.edited.opening),
      timeline: report.edited.timeline.map((e) => e.text),
    };
  }
  return {
    headline: join(g.headline),
    opening: join(g.opening) || (report.narrative ?? "").split("\n")[0],
    timeline: report.timeline.map((e) => e.text),
  };
}

export function ReportEditor({
  report,
  onVideo,
  onSaved,
  onCancel,
}: {
  report: Report;
  onVideo: boolean;
  onSaved: (report: Report) => void;
  onCancel: () => void;
}) {
  const start = current(report);
  const hasHeadline = report.edited ? report.edited.headline.length > 0 : (report.generation?.headline ?? []).length > 0;
  const [headline, setHeadline] = useState(start.headline);
  const [opening, setOpening] = useState(start.opening);
  const [timeline, setTimeline] = useState(start.timeline);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setSaving(true);
    setError(null);
    try {
      onSaved(await editReport(report.id, { headline: hasHeadline ? headline : null, opening, timeline }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The edit could not be saved.");
      setSaving(false);
    }
  }

  return (
    <section aria-label="Edit the report" className="space-y-4 rounded-lg border border-ns-accent/50 bg-ns-panel p-5">
      <p className="text-[13px] text-ns-muted">
        Edit the text only. Keep each citation in brackets after the sentence it supports, e.g. <code>[C3@14:05:02]</code>:
        a sentence with none is marked &quot;not cited&quot;, as the model&apos;s are. The model&apos;s text is kept.
        An empty timeline line is left out.
      </p>
      {hasHeadline && (
        <label className="block space-y-1">
          <span className="text-sm text-ns-muted">Headline</span>
          <textarea rows={2} value={headline} onChange={(e) => setHeadline(e.target.value)} className={FIELD} />
        </label>
      )}
      <label className="block space-y-1">
        <span className="text-sm text-ns-muted">Opening line</span>
        <textarea rows={3} value={opening} onChange={(e) => setOpening(e.target.value)} className={FIELD} />
      </label>
      {timeline.map((text, i) => (
        <label key={i} className="block space-y-1">
          <span className="text-sm text-ns-muted">Timeline · {moment(report.timeline[i].t, onVideo)}</span>
          <textarea
            rows={2}
            value={text}
            onChange={(e) => setTimeline(timeline.map((t, j) => (j === i ? e.target.value : t)))}
            className={FIELD}
          />
        </label>
      ))}
      {error && <p className="text-sm text-ns-fault">{error}</p>}
      <div className="flex gap-2">
        <button type="button" className={PRIMARY} disabled={saving || !opening.trim()} onClick={() => void save()}>
          Save
        </button>
        <button type="button" className={BUTTON} disabled={saving} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </section>
  );
}

export function ReportActions({
  report,
  canEdit,
  editing,
  showingOriginal,
  onEdit,
  onToggleOriginal,
  onChanged,
}: {
  report: Report;
  canEdit: boolean;
  editing: boolean;
  showingOriginal: boolean;
  onEdit: () => void;
  onToggleOriginal: () => void;
  onChanged: (report: Report) => void;
}) {
  const [busy, setBusy] = useState<"pdf" | "finalise" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const finalised = report.finalised_at !== null;

  async function download() {
    setBusy("pdf");
    setError(null);
    try {
      const url = URL.createObjectURL(await fetchReportPdf(report.id));
      const link = document.createElement("a");
      link.href = url;
      link.download = `incident-report-${report.id}.pdf`;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 10_000);
    } catch {
      setError("The PDF could not be made.");
    } finally {
      setBusy(null);
    }
  }

  async function finalise() {
    if (!window.confirm("Finalise this report? After this nobody can edit it.")) return;
    setBusy("finalise");
    setError(null);
    try {
      onChanged(await finaliseReport(report.id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The report could not be finalised.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" className={BUTTON} disabled={busy !== null} onClick={() => void download()}>
          {busy === "pdf" ? "Making the PDF…" : "Download PDF"}
        </button>
        {canEdit && !finalised && !editing && (
          <>
            <button type="button" className={BUTTON} disabled={busy !== null} onClick={onEdit}>
              Edit
            </button>
            <button type="button" className={PRIMARY} disabled={busy !== null} onClick={() => void finalise()}>
              Finalise
            </button>
          </>
        )}
        {finalised && (
          <span className="rounded-full bg-ns-live/15 px-2.5 py-0.5 text-xs font-medium text-ns-live">
            Finalised · read-only
          </span>
        )}
      </div>
      {(report.edited || finalised) && (
        <p className="text-[13px] text-ns-muted">
          {report.edited && (
            <>
              Edited by {report.edited_by_email ?? "a former user"}
              {report.edited_at && ` on ${exact.format(new Date(report.edited_at))}`}.{" "}
              <button
                type="button"
                onClick={onToggleOriginal}
                className="cursor-pointer text-ns-accent underline underline-offset-2 hover:text-ns-accent-hover"
              >
                {showingOriginal ? "Show the edited text" : "Show the model's text"}
              </button>
              {finalised ? " " : ""}
            </>
          )}
          {finalised &&
            `Finalised by ${report.finalised_by_email ?? "a former user"} on ${exact.format(new Date(report.finalised_at!))}.`}
        </p>
      )}
      {error && <p className="text-sm text-ns-fault">{error}</p>}
    </div>
  );
}
