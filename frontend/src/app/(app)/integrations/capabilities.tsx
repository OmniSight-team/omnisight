// Plain documentation of what an agent can use (OMNI-1504, D-73): the four capabilities, their inputs, outputs
// and an example, and how to connect. Kept in step with `services/mcp/omnisight_mcp/server.py` by hand.

interface Capability {
  name: string;
  kind: "Tool" | "Resource";
  scope: string;
  what: string;
  inputs: string[];
  output: string;
  example: string;
}

const CAPABILITIES: Capability[] = [
  {
    name: "search_video_semantics",
    kind: "Tool",
    scope: "search",
    what: "Finds the moments in the footage that match a description, best first. Searches what a frame shows and what happens over a short clip, and merges the two.",
    inputs: ["query: what to find, in plain words (1–1000 characters)", "k: how many moments, 1–50 (default 5)"],
    output: "results: each with segment_id, video or camera, timestamp_s, score, matched_by and a thumbnail URL; total; elapsed_ms",
    example: `search_video_semantics(query="a person running across the parking lot", k=3)
→ {"results": [{"segment_id": 134, "filename": "VIRAT_S_000101.mp4",
    "timestamp_s": 12.5, "score": 0.031, "matched_by": "both",
    "thumb_url": "https://localhost/thumbs/1/000133.jpg"}, …], "total": 3}`,
  },
  {
    name: "analyze_temporal_action",
    kind: "Tool",
    scope: "analyze",
    what: "What happens around one moment: the kept frames of the same recording or camera within 10 s either side, in time order, and the forecasting model's view at that moment where the setting has a model.",
    inputs: ["segment_id: a moment's id, from a search result or an alert"],
    output: "segment; neighbours (segment_id, timestamp_s, thumbnail); forecast (event_coming, score, theta, domain) or null, with forecast_note saying why",
    example: `analyze_temporal_action(segment_id=134)
→ {"segment": {…}, "neighbours": [{"segment_id": 133, "timestamp_s": 11.5}, …],
   "forecast": {"event_coming": false, "score": 0.12, "theta": 0.63,
                "domain": "surveillance"}, "forecast_note": null}`,
  },
  {
    name: "get_predictive_alerts",
    kind: "Tool",
    scope: "alerts:read",
    what: "The alerts OmniSight raised, newest first: an event the model expects soon, or a camera rule. Each points at a moment analyze_temporal_action can open.",
    inputs: ["status: new, confirmed or dismissed (optional; none: every state)", "limit: 1–100 (default 20)"],
    output: "alerts: each with id, event_type, camera or video, segment_id, confidence, expected_in_s, severity, status, raised_at",
    example: `get_predictive_alerts(status="new", limit=5)
→ {"alerts": [{"id": 41, "event_type": "Event coming: crime",
    "segment_id": 2210, "confidence": 0.91, "expected_in_s": 12.2,
    "severity": "high", "status": "new"}, …]}`,
  },
  {
    name: "alerts://live",
    kind: "Resource",
    scope: "alerts:stream",
    what: "The 20 newest alerts, same fields as get_predictive_alerts. Subscribe to it and the agent is told within about a second when a new alert is raised; it then reads the resource again and tells new alerts by id.",
    inputs: ["none: read it, or subscribe to it"],
    output: "alerts: the 20 newest, newest first",
    example: `subscribe to alerts://live
→ notification: alerts://live was updated
read alerts://live → {"alerts": [{"id": 42, …}, {"id": 41, …}]}`,
  },
];

const CODE = "overflow-x-auto rounded-md border border-ns-line bg-ns-ground p-3 font-mono text-[13px] leading-relaxed text-ns-soft";

export function ConnectHowTo({ endpoint }: { endpoint: string }) {
  return (
    <div className="space-y-3">
      <p className="text-ns-soft">
        Any MCP client can connect. Point it at the endpoint below over Streamable HTTP and send the key in the{" "}
        <code className="text-ns-text">Authorization</code> header. A key reaches only what its scopes allow, and never
        more than its user could see on the dashboard. Each key may make 60 calls a minute.
      </p>
      <pre className={CODE}>{`{
  "mcpServers": {
    "omnisight": {
      "url": "${endpoint}",
      "headers": { "Authorization": "Bearer osk_…" }
    }
  }
}`}</pre>
      <p className="text-sm text-ns-muted">
        In Python, with FastMCP: <code className="text-ns-soft">{`Client("${endpoint}", auth="osk_…")`}</code>.
      </p>
    </div>
  );
}

export function Capabilities() {
  return (
    <ul className="grid gap-4 xl:grid-cols-2">
      {CAPABILITIES.map((c) => (
        <li key={c.name} className="space-y-3 rounded-lg border border-ns-line bg-ns-panel p-4">
          <div className="flex flex-wrap items-baseline gap-2">
            <h3 className="font-mono text-base font-semibold">{c.name}</h3>
            <span className="rounded-full border border-ns-line px-2 py-px text-xs text-ns-muted">{c.kind}</span>
            <span className="ml-auto text-xs text-ns-muted">
              needs <code className="text-ns-soft">{c.scope}</code>
            </span>
          </div>
          <p className="text-ns-soft">{c.what}</p>
          <dl className="space-y-2 text-sm">
            <div>
              <dt className="text-ns-muted">Inputs</dt>
              <dd>
                <ul className="list-disc pl-5 text-ns-soft">
                  {c.inputs.map((input) => (
                    <li key={input}>{input}</li>
                  ))}
                </ul>
              </dd>
            </div>
            <div>
              <dt className="text-ns-muted">Output</dt>
              <dd className="text-ns-soft">{c.output}</dd>
            </div>
          </dl>
          <pre className={CODE}>{c.example}</pre>
        </li>
      ))}
    </ul>
  );
}
