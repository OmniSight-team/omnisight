"use client";

import { useRouter } from "next/navigation";
import { useEffect, useId, useState } from "react";

import { ApiError, type Site, generateManualReport, listSites } from "@/lib/api-client";

import { CONTROL, PRIMARY } from "./shared";

// A report on a manual incident (OMNI-1405, D-75), for footage with no forecaster alert (WTS has none): the operator
// picks a site, the camera the incident is seen from, and the time; the report is written across the site's cameras
// by the same background job as a report on an alert. Not a route: only `page.tsx` files are.

// "0:45.2", "45.2" or "1:02" as seconds; null if it is not a time.
function seconds(text: string): number | null {
  const match = text.trim().match(/^(?:(\d+):)?(\d+(?:\.\d+)?)$/);
  if (!match) return null;
  const value = (match[1] ? Number(match[1]) * 60 : 0) + Number(match[2]);
  return Number.isFinite(value) ? value : null;
}

export function ManualIncidentForm() {
  const router = useRouter();
  const ids = useId();
  const [sites, setSites] = useState<Site[] | null>(null);
  const [siteId, setSiteId] = useState("");
  const [position, setPosition] = useState("1");
  const [time, setTime] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listSites()
      .then((rows) => {
        setSites(rows);
        if (rows.length > 0) setSiteId(String(rows[0].id));
      })
      .catch(() => setSites([]));
  }, []);

  const site = sites?.find((s) => String(s.id) === siteId) ?? null;
  const onVideo = site?.kind === "video";
  const at = onVideo ? seconds(time) : null;
  const ready = site !== null && (onVideo ? at !== null : time !== "");

  if (sites === null || sites.length === 0) return null;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!site || !ready) return;
    setBusy(true);
    setError(null);
    try {
      const { report_id } = await generateManualReport({
        site_id: site.id,
        position: Number(position),
        ...(onVideo ? { at_s: at ?? 0 } : { at: time }),
        ...(description.trim() ? { description: description.trim() } : {}),
      });
      router.push(`/reports/${report_id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not ask for the report.");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 rounded-lg border border-ns-line bg-ns-panel px-4 py-3.5">
      <div>
        <h2 className="font-medium">Report an incident across a site&apos;s cameras</h2>
        <p className="mt-0.5 text-sm text-ns-muted">
          For footage with no alert: pick the site, the camera you saw it on and the moment. The report uses every
          camera of the site.
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-x-4 gap-y-3 text-sm">
        <label className="flex flex-col gap-1">
          <span className="text-ns-muted">Site</span>
          <select
            value={siteId}
            onChange={(event) => {
              setSiteId(event.target.value);
              setPosition("1");
              setTime("");
            }}
            className={CONTROL}
          >
            {sites.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} · {s.members.length} {s.kind === "video" ? "views" : "cameras"}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-ns-muted">Seen on</span>
          <select value={position} onChange={(event) => setPosition(event.target.value)} className={`${CONTROL} max-w-[22rem]`}>
            {site?.members.map((m) => (
              <option key={m.position} value={m.position}>
                camera {m.position} · {m.name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-ns-muted">{onVideo ? "Time in the video (m:ss)" : "Time"}</span>
          {onVideo ? (
            <input
              value={time}
              onChange={(event) => setTime(event.target.value)}
              placeholder="0:45"
              aria-describedby={`${ids}-time`}
              className={`${CONTROL} w-28`}
            />
          ) : (
            <input type="datetime-local" step={1} value={time} onChange={(event) => setTime(event.target.value)} className={CONTROL} />
          )}
        </label>
        <label className="flex min-w-[14rem] flex-1 flex-col gap-1">
          <span className="text-ns-muted">What you saw (optional)</span>
          <input
            value={description}
            maxLength={300}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="a car hits a pedestrian"
            className={CONTROL}
          />
        </label>
        <button type="submit" disabled={!ready || busy} className={PRIMARY}>
          {busy ? "Asking…" : "Generate report"}
        </button>
      </div>
      {onVideo && time !== "" && at === null && (
        <p id={`${ids}-time`} className="text-sm text-ns-fault">
          Write the time as minutes:seconds, e.g. 0:45.
        </p>
      )}
      {error && <p className="text-sm text-ns-fault">{error}</p>}
    </form>
  );
}
