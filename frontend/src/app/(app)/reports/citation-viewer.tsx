"use client";

// A citation opened (OMNI-1401): the footage at the cited moment beside the cited frame, in a modal. A video
// citation plays the video, paused at that second. A camera keeps frames, not a recording (K-29), so a camera
// citation steps through the camera's stored frames from 5 s before to 5 s after, starting on the cited one,
// played at the pace they were captured. Footage that is gone says "Footage not available", never an error.

import { useEffect, useRef, useState } from "react";

import {
  type AroundFrame,
  type ReportCitation,
  fetchFrameImage,
  getCitationAround,
} from "@/lib/api-client";

import { BUTTON, moment } from "./shared";

const GONE = "Footage not available";
// A flip-book frame stays up at least this long, at most the second.
const MIN_STEP_MS = 80;
const MAX_STEP_MS = 1_000;

function Gone({ why }: { why?: string }) {
  return (
    <div className="flex aspect-video w-full flex-col items-center justify-center gap-1 bg-black text-sm text-ns-muted">
      <span>{GONE}</span>
      {why && <span className="text-[12px]">{why}</span>}
    </div>
  );
}

// A token-checked frame as an object URL, freed when it changes or the viewer closes.
function useFrame(frameUrl: string | null): {
  src: string | null;
  failed: boolean;
} {
  const [state, setState] = useState<{
    url: string | null;
    src: string | null;
    failed: boolean;
  }>({
    url: null,
    src: null,
    failed: false,
  });
  useEffect(() => {
    if (!frameUrl) return;
    let alive = true;
    let made: string | null = null;
    fetchFrameImage(frameUrl)
      .then((blob) => {
        made = URL.createObjectURL(blob);
        if (alive) setState({ url: frameUrl, src: made, failed: false });
        else URL.revokeObjectURL(made);
      })
      .catch(
        () => alive && setState({ url: frameUrl, src: null, failed: true }),
      );
    return () => {
      alive = false;
      if (made) URL.revokeObjectURL(made);
    };
  }, [frameUrl]);
  const current = state.url === frameUrl;
  return {
    src: current ? state.src : null,
    failed: !frameUrl || (current && state.failed),
  };
}

function CitedFrame({ citation }: { citation: ReportCitation }) {
  const frame = useFrame(citation.frame_url);
  if (frame.src) {
    return (
      // An object URL of a token-checked frame: next/image cannot load it.
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={frame.src}
        alt={`Cited frame ${citation.id}`}
        className="block aspect-video w-full bg-black object-contain"
      />
    );
  }
  if (frame.failed && citation.thumb_url) {
    // The full frame is gone but its thumbnail is still served.
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={citation.thumb_url}
        alt={`Cited frame ${citation.id}`}
        className="block aspect-video w-full bg-black object-contain"
      />
    );
  }
  if (frame.failed) return <Gone />;
  return <div className="aspect-video w-full animate-pulse bg-ns-raised" />;
}

function VideoAtMoment({ citation }: { citation: ReportCitation }) {
  const [failed, setFailed] = useState(false);
  if (!citation.playback_url || failed)
    return (
      <Gone why={failed ? "The video file could not be played." : undefined} />
    );
  return (
    <video
      src={citation.playback_url}
      controls
      preload="auto"
      className="block aspect-video w-full bg-black"
      onLoadedMetadata={(event) => {
        const player = event.currentTarget;
        player.pause();
        player.currentTime = Math.min(
          citation.timestamp_s,
          player.duration || citation.timestamp_s,
        );
      }}
      onError={() => setFailed(true)}
    />
  );
}

function CameraAtMoment({
  reportId,
  citation,
}: {
  reportId: number;
  citation: ReportCitation;
}) {
  const [frames, setFrames] = useState<AroundFrame[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [at, setAt] = useState(0);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    let alive = true;
    getCitationAround(reportId, citation.id)
      .then((list) => {
        if (!alive) return;
        setFrames(list);
        setAt(
          Math.max(
            0,
            list.findIndex((f) => f.cited),
          ),
        );
      })
      .catch(() => alive && setFailed(true));
    return () => {
      alive = false;
    };
  }, [reportId, citation.id]);

  // Playing stops by itself on the last frame.
  const running = playing && frames !== null && at < frames.length - 1;

  // Played at the pace the frames were captured: the gap to the next one, within bounds.
  useEffect(() => {
    if (!running || !frames) return;
    const gap = (frames[at + 1].timestamp_s - frames[at].timestamp_s) * 1000;
    const timer = window.setTimeout(
      () => setAt(at + 1),
      Math.min(MAX_STEP_MS, Math.max(MIN_STEP_MS, gap)),
    );
    return () => window.clearTimeout(timer);
  }, [running, at, frames]);

  const shown = frames?.[at] ?? null;
  const frame = useFrame(shown?.frame_url ?? null);

  if (failed || (frames !== null && frames.length === 0)) return <Gone />;
  if (frames === null || !shown)
    return <div className="aspect-video w-full animate-pulse bg-ns-raised" />;

  return (
    <div className="space-y-2">
      {frame.src ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={frame.src}
          alt={`Camera frame at ${moment(shown.timestamp_s, false)}`}
          className="block aspect-video w-full bg-black object-contain"
        />
      ) : frame.failed ? (
        <Gone />
      ) : (
        <div className="aspect-video w-full bg-black" />
      )}
      <div className="flex flex-wrap items-center gap-2 text-[13px]">
        <button
          type="button"
          className={BUTTON}
          disabled={at === 0}
          onClick={() => {
            setPlaying(false);
            setAt(at - 1);
          }}
        >
          ◀ Earlier
        </button>
        <button
          type="button"
          className={BUTTON}
          onClick={() => {
            if (!running && at >= frames.length - 1) setAt(0);
            setPlaying(!running);
          }}
        >
          {running ? "Pause" : "Play"}
        </button>
        <button
          type="button"
          className={BUTTON}
          disabled={at >= frames.length - 1}
          onClick={() => {
            setPlaying(false);
            setAt(at + 1);
          }}
        >
          Later ▶
        </button>
        <span className="text-ns-muted">
          {moment(shown.timestamp_s, false)} · frame {at + 1} of {frames.length}
          {shown.cited
            ? " · the cited frame"
            : ` · ${(shown.timestamp_s - citation.timestamp_s).toFixed(1)} s from it`}
        </span>
      </div>
      <p className="text-[12px] text-ns-muted">
        A camera keeps its stored frames, not a video: these are its frames 5 s
        either side.
      </p>
    </div>
  );
}

export function CitationViewer({
  reportId,
  citation,
  onClose,
}: {
  reportId: number;
  citation: ReportCitation;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const box = dialog.current;
    if (box && !box.open) box.showModal();
  }, []);

  const onVideo = citation.video_id !== null;
  const where =
    citation.video ??
    citation.camera ??
    (onVideo ? `Video ${citation.video_id}` : `Camera ${citation.camera_id}`);

  return (
    <dialog
      ref={dialog}
      aria-labelledby="citation-title"
      onClose={onClose}
      onClick={(event) => {
        // A click on the backdrop (the dialog element itself, outside its box) closes it.
        if (event.target === dialog.current) dialog.current?.close();
      }}
      className="m-auto w-[min(96vw,1100px)] rounded-lg border border-ns-line-strong bg-ns-raised p-0 text-ns-text shadow-[0_24px_64px_rgba(0,0,0,0.55)] backdrop:bg-black/60"
    >
      <div className="space-y-4 p-5 font-console tabular-nums">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2
              id="citation-title"
              className="text-lg font-semibold text-ns-accent"
            >
              {citation.id}
            </h2>
            <p className="text-sm text-ns-muted">
              {where} · {moment(citation.timestamp_s, onVideo)}
            </p>
          </div>
          <button
            type="button"
            onClick={() => dialog.current?.close()}
            className={BUTTON}
          >
            Close
          </button>
        </div>
        <div className="grid gap-4 md:grid-cols-[3fr_2fr]">
          <section
            aria-label="The footage at that moment"
            className="space-y-1.5"
          >
            <h3 className="text-sm text-ns-muted">
              {onVideo
                ? "The video at that moment"
                : "The camera around that moment"}
            </h3>
            {onVideo ? (
              <VideoAtMoment citation={citation} />
            ) : (
              <CameraAtMoment reportId={reportId} citation={citation} />
            )}
          </section>
          <section aria-label="The cited frame" className="space-y-1.5">
            <h3 className="text-sm text-ns-muted">The cited frame</h3>
            <CitedFrame citation={citation} />
          </section>
        </div>
      </div>
    </dialog>
  );
}
