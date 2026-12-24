"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { Fragment, useCallback, useEffect, useState } from "react";

import {
  ApiError,
  type CheckedSentence,
  type Report,
  type ReportCitation,
  type ReportSiteMember,
  type ReportStatus,
  generateManualReport,
  generateReport,
  getReport,
} from "@/lib/api-client";

import { useAuth } from "@/lib/auth-context";

import { CitationViewer } from "../citation-viewer";
import { ReportActions, ReportEditor } from "../report-actions";
import { BUTTON, PAGE, PRIMARY, RUNNING, StatusPill, eventName, exact, footageName, moment } from "../shared";

// One incident report (OMNI-1305, FR-7, D-74). While it runs: the step it is on, refreshed every 2 s. Once
// done: the chronological account, each sentence with the evidence frames it cites, a sentence the grounding
// check flagged shown as "not cited" (never as fact); the evidence gallery; the footage and the window; how it
// was made. A report the fake backend wrote says so at the top. Once failed: why, and a way to try again.
// OMNI-1401: every citation, in a sentence or in the evidence, opens the footage at that moment beside the
// cited frame (`CitationViewer`). OMNI-1403: operators and analysts edit the text and finalise it; everyone who
// reads it downloads the PDF (`ReportActions`). An edited report shows the edit, with the model's text a click away.
// OMNI-1405: a report across the cameras of a site says which camera each timeline line's frames come from, and
// groups its evidence by camera; a report can be on a manual incident instead of an alert.

const REFRESH_MS = 2_000;
// Who may edit and finalise (D-75); admins read and download only.
const EDITORS = new Set(["operator", "analyst"]);

const STEPS: { status: ReportStatus; label: string }[] = [
  { status: "queued", label: "Waiting for the reporter" },
  { status: "gathering_evidence", label: "Gathering the evidence" },
  { status: "writing", label: "Writing the account" },
];

// The `footage` key of a citation's video or camera, as the reporter names a site's members.
function footageOf(c: Pick<ReportCitation, "video_id" | "camera_id">): string {
  return c.video_id !== null ? `video:${c.video_id}` : `camera:${c.camera_id}`;
}

// "camera 2 · 20231006_27_SN19_T1_192.168.0.13_1.mp4"
function cameraLabel(m: ReportSiteMember): string {
  return `camera ${m.position} · ${m.name}`;
}

// The site's cameras a timeline line cites, in site order.
function CamerasOf({ ids, citations, members }: { ids: string[]; citations: ReportCitation[]; members: ReportSiteMember[] }) {
  const footages = new Set(citations.filter((c) => ids.includes(c.id)).map(footageOf));
  const cited = members.filter((m) => footages.has(m.footage));
  if (cited.length === 0) return null;
  return (
    <span className="mt-0.5 flex flex-wrap gap-1.5">
      {cited.map((m) => (
        <span key={m.footage} className="max-w-full truncate rounded bg-ns-raised px-1.5 py-px text-xs text-ns-soft" title={m.name}>
          {cameraLabel(m)}
        </span>
      ))}
    </span>
  );
}

// A citation id as an anchor name: "C3@14:05:02-2" → "cite-C3-14-05-02-2".
function anchor(id: string): string {
  return `cite-${id.replace(/[^A-Za-z0-9-]/g, "-")}`;
}

function Progress({ report, now }: { report: Report; now: number }) {
  const at = STEPS.findIndex((step) => step.status === report.status);
  const seconds = Math.max(0, Math.round((now - new Date(report.created_at).getTime()) / 1000));
  return (
    <section aria-live="polite" className="space-y-4 rounded-lg border border-ns-line bg-ns-panel p-5">
      <ol className="space-y-2.5">
        {STEPS.map((step, i) => {
          const state = i < at ? "done" : i === at ? "now" : "later";
          return (
            <li key={step.status} className="flex items-center gap-3">
              <span
                aria-hidden="true"
                className={`h-2.5 w-2.5 rounded-full ${
                  state === "done" ? "bg-ns-live" : state === "now" ? "animate-pulse bg-ns-attention" : "bg-ns-raised"
                }`}
              />
              <span className={state === "later" ? "text-ns-muted" : state === "now" ? "font-medium" : "text-ns-soft"}>
                {step.label}
                {state === "now" && <span className="sr-only"> (in progress)</span>}
              </span>
            </li>
          );
        })}
      </ol>
      <p className="text-[13px] text-ns-muted">
        {seconds} s so far. The model starts when it is first called, which can take a few minutes; later reports
        are faster. You can leave this page: the report keeps going and appears in the list.
      </p>
    </section>
  );
}

type OpenCitation = (id: string) => void;

// A sentence's text with each [id, id] group turned into links that open that moment (OMNI-1401).
function SentenceText({
  sentence,
  known,
  onOpen,
}: {
  sentence: CheckedSentence;
  known: Set<string>;
  onOpen: OpenCitation;
}) {
  const parts = sentence.text.split(/(\[[^\]]*\])/g);
  return (
    <>
      {parts.map((part, i) => {
        const group = part.match(/^\[([^\]]*)\]$/);
        if (!group) return <Fragment key={i}>{part}</Fragment>;
        const ids = group[1]
          .split(/[,;]/)
          .map((id) => id.trim())
          .filter(Boolean);
        return (
          <span key={i} className="inline-flex flex-wrap gap-1 align-baseline">
            {ids.map((id) =>
              known.has(id) ? (
                <button
                  key={id}
                  type="button"
                  onClick={() => onOpen(id)}
                  title="Open the footage at this moment"
                  className="cursor-pointer rounded bg-ns-raised px-1.5 text-[12px] text-ns-accent underline decoration-ns-accent/40 underline-offset-2 outline-none hover:text-ns-accent-hover focus-visible:ring-2 focus-visible:ring-ns-accent"
                >
                  {id}
                </button>
              ) : (
                <span key={id} title="Not a frame of this report's evidence" className="rounded bg-ns-fault/15 px-1.5 text-[12px] text-ns-fault">
                  {id}
                </span>
              ),
            )}
          </span>
        );
      })}
    </>
  );
}

function Sentences({
  sentences,
  known,
  onOpen,
}: {
  sentences: CheckedSentence[];
  known: Set<string>;
  onOpen: OpenCitation;
}) {
  return (
    <>
      {sentences.map((sentence, i) =>
        sentence.grounded ? (
          <span key={i}>
            <SentenceText sentence={sentence} known={known} onOpen={onOpen} />{" "}
          </span>
        ) : (
          <span key={i} className="text-ns-muted italic" title="The grounding check flagged this sentence: it cites no frame of the evidence">
            <span className="mr-1 rounded border border-ns-attention/60 px-1 text-[11px] font-medium text-ns-attention not-italic">
              not cited
            </span>
            <SentenceText sentence={sentence} known={known} onOpen={onOpen} />{" "}
          </span>
        ),
      )}
    </>
  );
}

function Evidence({ citation, onOpen }: { citation: ReportCitation; onOpen: OpenCitation }) {
  const onVideo = citation.video_id !== null;
  const picture = citation.thumb_url ? (
    // A thumbnail nginx serves straight off the volume (OMNI-307).
    // eslint-disable-next-line @next/next/no-img-element
    <img src={citation.thumb_url} alt={`Evidence frame ${citation.id}`} className="block aspect-video w-full object-cover" />
  ) : (
    <span className="flex aspect-video w-full items-center justify-center text-xs text-ns-muted">No picture</span>
  );
  const where = citation.video ?? citation.camera ?? (onVideo ? `Video ${citation.video_id}` : `Camera ${citation.camera_id}`);
  return (
    <li id={anchor(citation.id)} className="scroll-mt-6 overflow-hidden rounded-md border border-ns-line bg-ns-panel target:ring-2 target:ring-ns-accent">
      <button
        type="button"
        onClick={() => onOpen(citation.id)}
        title="Open the footage at this moment"
        className="block w-full cursor-pointer bg-black outline-none focus-visible:ring-2 focus-visible:ring-ns-accent"
      >
        {picture}
      </button>
      <div className="space-y-0.5 px-2.5 py-2 text-[13px]">
        <p className="font-medium text-ns-accent">{citation.id}</p>
        <p className="text-ns-muted">
          {where} · {moment(citation.timestamp_s, onVideo)}
        </p>
      </div>
    </li>
  );
}

function Done({
  report,
  canEdit,
  onChanged,
}: {
  report: Report;
  canEdit: boolean;
  onChanged: (report: Report) => void;
}) {
  const known = new Set(report.citations.map((c) => c.id));
  const [opened, setOpened] = useState<ReportCitation | null>(null);
  const [editing, setEditing] = useState(false);
  const [showOriginal, setShowOriginal] = useState(false);
  const onOpen: OpenCitation = (id) => setOpened(report.citations.find((c) => c.id === id) ?? null);
  const g = report.generation ?? {};
  const ev = g.evidence ?? {};
  // The evidence's footage, not the alert's: a replay alert is on a camera, but its frames are the stored video's.
  const onVideo = ev.footage ? ev.footage.startsWith("video:") : report.video_id !== null;
  const video = report.citations.find((c) => c.video_id !== null);
  // On a site the citations span several cameras, so the first one may not be where it was seen from (OMNI-1405).
  const footage =
    onVideo && video && !ev.site ? (video.video ?? `Video ${video.video_id}`) : footageName(report);
  // The edit when there is one (OMNI-1403), else the model's text.
  const edit = report.edited && !showOriginal ? report.edited : null;
  const opening = edit ? edit.opening : (g.opening ?? []);
  const headline = edit ? edit.headline : (g.headline ?? []);
  const timeline = edit ? edit.timeline.filter((item) => item.text) : report.timeline;
  // The grounding of the text shown: an edit's sentences are checked as the model's are (OMNI-1403).
  const editChecked = edit ? [...edit.headline, ...edit.opening, ...edit.timeline.flatMap((e) => e.sentences)] : null;
  const grounding = editChecked
    ? { sentences: editChecked.length, flagged: editChecked.filter((s) => !s.grounded).length }
    : g.grounding;
  const fake = report.model === "fake" || g.backend === "fake";
  const site = ev.site ?? null;
  const what = report.alert_id === null ? "the incident" : "the alert";
  const window =
    ev.alert_timestamp_s !== undefined && ev.R_s !== undefined
      ? `${moment(onVideo ? Math.max(0, ev.alert_timestamp_s - ev.R_s) : ev.alert_timestamp_s - ev.R_s, onVideo)} to ${moment(ev.alert_timestamp_s + ev.R_s, onVideo)}, ${ev.R_s} s either side of ${what} at ${moment(ev.alert_timestamp_s, onVideo)}${site ? `, the same span on every camera of the site` : ""}`
      : null;
  // The evidence by camera, in site order (OMNI-1405); one group on a report of one camera.
  const groups = site
    ? site.members
        .map((m) => ({ member: m, citations: report.citations.filter((c) => footageOf(c) === m.footage) }))
        .filter((group) => group.citations.length > 0)
    : [{ member: null, citations: report.citations }];

  return (
    <div className="space-y-6">
      {fake && (
        <p role="note" className="rounded-lg border border-ns-attention/50 bg-ns-attention/10 px-4 py-3 text-sm text-ns-attention">
          Not written by a vision–language model: this report was made with the test backend, which describes no frame.
          The evidence below is real.
        </p>
      )}

      <dl className="grid gap-x-8 gap-y-1 text-sm sm:grid-cols-[auto_1fr]">
        {onVideo && report.camera_id !== null && (
          <>
            <dt className="text-ns-muted">Camera</dt>
            <dd>{footageName(report)}</dd>
          </>
        )}
        {site && (
          <>
            <dt className="text-ns-muted">Site</dt>
            <dd>
              {site.name} · evidence from {groups.length} of {site.members.length} cameras
            </dd>
          </>
        )}
        {report.incident && (
          <>
            <dt className="text-ns-muted">Incident</dt>
            <dd>{report.incident.description ?? "No description"} · reported by hand (no alert)</dd>
          </>
        )}
        <dt className="text-ns-muted">{site ? "Seen from" : onVideo ? "Video" : "Camera"}</dt>
        <dd>{footage}</dd>
        {window && (
          <>
            <dt className="text-ns-muted">Window</dt>
            <dd>{window}</dd>
          </>
        )}
        {grounding && (
          <>
            <dt className="text-ns-muted">{edit ? "Grounding (edit)" : "Grounding"}</dt>
            <dd className={grounding.flagged > 0 ? "text-ns-attention" : undefined}>
              {grounding.flagged === 0
                ? `Every sentence (${grounding.sentences}) cites the evidence`
                : `${grounding.flagged} of ${grounding.sentences} sentences cite no evidence and are marked "not cited"`}
            </dd>
          </>
        )}
      </dl>

      <ReportActions
        report={report}
        canEdit={canEdit}
        editing={editing}
        showingOriginal={showOriginal}
        onEdit={() => {
          setShowOriginal(false);
          setEditing(true);
        }}
        onToggleOriginal={() => setShowOriginal(!showOriginal)}
        onChanged={onChanged}
      />

      {editing && (
        <ReportEditor
          report={report}
          onVideo={onVideo}
          onSaved={(saved) => {
            setEditing(false);
            onChanged(saved);
          }}
          onCancel={() => setEditing(false)}
        />
      )}

      {!editing && headline.length > 0 && (
        <section aria-label="Headline" className="rounded-lg border border-ns-line bg-ns-panel px-5 py-4">
          <p className="text-[13px] text-ns-muted">Headline</p>
          <p className="mt-1 text-xl leading-snug font-semibold">
            <Sentences sentences={headline} known={known} onOpen={onOpen} />
          </p>
          {headline.some((s) => s.claims_nothing) && (
            <p className="mt-1 text-[13px] text-ns-muted">
              The model found nothing in the evidence frames that shows what happened, so it names no event.
            </p>
          )}
        </section>
      )}

      {!editing && (
      <section aria-labelledby="account" className="space-y-3">
        <h2 id="account" className="text-lg font-semibold">
          What happened
        </h2>
        {opening.length > 0 ? (
          <p className="text-ns-soft">
            <Sentences sentences={opening} known={known} onOpen={onOpen} />
          </p>
        ) : (
          report.narrative && <p className="text-ns-soft">{report.narrative.split("\n")[0]}</p>
        )}
        <ol className="space-y-2 border-l border-ns-line pl-4">
          {timeline.map((item, i) => (
            <li key={i} className="relative">
              <span aria-hidden="true" className="absolute top-2 -left-[21px] h-2 w-2 rounded-full bg-ns-accent" />
              <span className="mr-2 text-sm text-ns-muted">{moment(item.t, onVideo)}</span>
              {item.sentences.length > 0 ? (
                <Sentences sentences={item.sentences} known={known} onOpen={onOpen} />
              ) : (
                item.text
              )}
              {site && <CamerasOf ids={item.citation_ids} citations={report.citations} members={site.members} />}
            </li>
          ))}
        </ol>
        {edit && <p className="text-[13px] text-ns-muted">The edited text. The model&apos;s own is kept.</p>}
      </section>
      )}

      <section aria-labelledby="evidence" className="space-y-3">
        <h2 id="evidence" className="text-lg font-semibold">
          Evidence <span className="text-sm font-normal text-ns-muted">({report.citations.length} frames, in time order)</span>
        </h2>
        {groups.map(({ member, citations }) => (
          <div key={member?.footage ?? "all"} className="space-y-2">
            {member && (
              <h3 className="text-sm font-medium text-ns-soft">
                {cameraLabel(member)}{" "}
                <span className="font-normal text-ns-muted">
                  · {citations.length} frame{citations.length === 1 ? "" : "s"}
                  {member.overlap < 1 ? ` · overlap ${member.overlap}` : " · where it was seen from"}
                </span>
              </h3>
            )}
            <ul className="grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-3">
              {citations.map((citation) => (
                <Evidence key={citation.id} citation={citation} onOpen={onOpen} />
              ))}
            </ul>
          </div>
        ))}
      </section>

      <p className="text-[13px] text-ns-muted">
        Written by {fake ? "the test backend" : (report.model ?? "an unknown model")}
        {g.revision && ` (revision ${g.revision.slice(0, 8)})`}
        {g.gpu && ` on ${g.gpu}`}
        {g.model_seconds !== undefined && `; the model took ${g.model_seconds} s`}
        {g.seconds !== undefined && `, ${g.seconds} s in all`}
        {ev.q_text && `. Evidence searched for "${ev.q_text}"`}.
      </p>

      {opened && (
        <CitationViewer key={opened.id} reportId={report.id} citation={opened} onClose={() => setOpened(null)} />
      )}
    </div>
  );
}

export default function ReportPage() {
  const params = useParams<{ id: string }>();
  const reportId = Number(params.id);
  const router = useRouter();
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);
  const [now, setNow] = useState(() => Date.now());
  const { user } = useAuth();
  const canEdit = user !== null && EDITORS.has(user.role);

  const load = useCallback(() => {
    getReport(reportId)
      .then((r) => {
        setReport(r);
        setNow(Date.now());
        setError(null);
      })
      .catch((err) =>
        setError(err instanceof ApiError && err.status === 404 ? "There is no such report." : "Could not load the report."),
      );
  }, [reportId]);

  const running = report !== null && RUNNING.includes(report.status);
  useEffect(() => {
    load();
  }, [load]);
  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(load, REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [load, running]);

  async function retry() {
    if (!report) return;
    setRetrying(true);
    try {
      const incident = report.incident;
      const { report_id } =
        report.alert_id !== null
          ? await generateReport(report.alert_id)
          : await generateManualReport({
              site_id: incident!.site_id,
              position: incident!.position,
              ...(incident!.at_s !== undefined ? { at_s: incident!.at_s } : { at: incident!.at }),
              ...(incident!.description ? { description: incident!.description } : {}),
            });
      router.push(`/reports/${report_id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The report could not be started again.");
      setRetrying(false);
    }
  }

  return (
    <main className={PAGE}>
      <Link href="/reports" className="text-sm text-ns-accent no-underline hover:text-ns-accent-hover hover:underline">
        ← All reports
      </Link>

      {report && (
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl leading-tight font-semibold">
              {eventName(report.event_type)} · {footageName(report)}
            </h1>
            <StatusPill status={report.status} />
          </div>
          <p className="mt-1 text-ns-muted">
            Incident report #{report.id} on{" "}
            {report.alert_id !== null
              ? `alert #${report.alert_id}`
              : `a manual incident at ${report.incident?.at_s !== undefined ? moment(report.incident.at_s, true) : report.incident?.at ? exact.format(new Date(report.incident.at)) : "?"}`}
            {report.site_name ? ` (site ${report.site_name})` : ""}, asked for{" "}
            {report.generated_by_email ? `by ${report.generated_by_email} ` : ""}on {exact.format(new Date(report.created_at))}
          </p>
        </div>
      )}

      {error && <p className="text-sm text-ns-fault">{error}</p>}
      {report === null && !error && <p className="text-ns-muted">Loading the report…</p>}

      {report && running && <Progress report={report} now={now} />}

      {report?.status === "failed" && (
        <section role="alert" className="space-y-3 rounded-lg border border-ns-fault/50 bg-ns-fault/10 p-5">
          <p className="font-medium text-ns-fault">The report could not be written.</p>
          <p className="text-sm text-ns-soft">{report.error}</p>
          <p className="text-[13px] text-ns-muted">Nothing was written without the evidence and the model, so no account is shown.</p>
          {canEdit && (
            <button type="button" disabled={retrying} onClick={() => void retry()} className={PRIMARY}>
              Try again
            </button>
          )}
        </section>
      )}

      {report?.status === "done" && <Done report={report} canEdit={canEdit} onChanged={setReport} />}

      {report?.status === "done" && (
        <Link href="/alerts" className={BUTTON}>
          Back to alerts
        </Link>
      )}
    </main>
  );
}
