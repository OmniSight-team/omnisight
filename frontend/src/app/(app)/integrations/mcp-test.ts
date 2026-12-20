// The connection test (OMNI-1504): calls each capability through the real MCP endpoint (`/mcp`, through nginx)
// with the key, as an agent would, so an admin can confirm a setup without writing code. A small client of MCP's
// Streamable HTTP transport (JSON-RPC over POST; answers as JSON or as one server-sent event), on the handshake-era
// protocol, so no MCP library is added to the frontend. Agents themselves use a real MCP client (OMNI-1505).

const PROTOCOL = "2025-06-18";
const MCP_PATH = "/mcp";

export const SAMPLE_QUERY = "a person walking";

export interface TestStep {
  name: string;
  ok: boolean | null; // null: skipped
  detail: string;
  ms: number | null;
}

class McpError extends Error {}

interface JsonRpcAnswer {
  id?: number;
  result?: Record<string, unknown>;
  error?: { code: number; message: string };
}

function parse(text: string, contentType: string | null): JsonRpcAnswer[] {
  if (contentType?.includes("text/event-stream")) {
    return text
      .split(/\r?\n\r?\n/)
      .map((event) =>
        event
          .split(/\r?\n/)
          .filter((line) => line.startsWith("data:"))
          .map((line) => line.slice(5).trimStart())
          .join("\n"),
      )
      .filter((data) => data !== "")
      .map((data) => JSON.parse(data) as JsonRpcAnswer);
  }
  return text ? [JSON.parse(text) as JsonRpcAnswer] : [];
}

class McpSession {
  private sessionId: string | null = null;
  private nextId = 1;

  constructor(private readonly key: string) {}

  private headers(): Headers {
    const headers = new Headers({
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
      Authorization: `Bearer ${this.key}`,
      "MCP-Protocol-Version": PROTOCOL,
    });
    if (this.sessionId) headers.set("Mcp-Session-Id", this.sessionId);
    return headers;
  }

  async call(method: string, params: Record<string, unknown> = {}): Promise<Record<string, unknown>> {
    const id = this.nextId++;
    const response = await fetch(MCP_PATH, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ jsonrpc: "2.0", id, method, params }),
    });
    this.sessionId = response.headers.get("Mcp-Session-Id") ?? this.sessionId;
    if (response.headers.get("Content-Type")?.includes("text/html")) {
      // A web page, not the MCP server: this address does not route /mcp (only nginx does).
      throw new McpError(
        `no MCP server at ${window.location.origin}${MCP_PATH}: open OmniSight through nginx (https://localhost), not the dev server`,
      );
    }
    const text = await response.text();
    if (!response.ok && !text) throw new McpError(`the MCP server answered ${response.status}`);
    const answer = parse(text, response.headers.get("Content-Type")).find((a) => a.id === id);
    if (!answer) throw new McpError(`no answer from the MCP server (${response.status})`);
    if (answer.error) throw new McpError(answer.error.message);
    return answer.result ?? {};
  }

  async notify(method: string): Promise<void> {
    await fetch(MCP_PATH, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ jsonrpc: "2.0", method }),
    });
  }

  async close(): Promise<void> {
    if (this.sessionId) await fetch(MCP_PATH, { method: "DELETE", headers: this.headers() }).catch(() => {});
  }
}

interface ToolResult {
  isError?: boolean;
  content?: { type: string; text?: string }[];
  structuredContent?: Record<string, unknown>;
}

// A tool call that failed comes back as a result marked as an error, its message in the text.
function toolOutcome(result: Record<string, unknown>): Record<string, unknown> {
  const r = result as ToolResult;
  if (r.isError) throw new McpError(r.content?.find((c) => c.type === "text")?.text ?? "the tool failed");
  return r.structuredContent ?? {};
}

async function timed<T>(work: () => Promise<T>): Promise<[T, number]> {
  const started = performance.now();
  const value = await work();
  return [value, Math.round(performance.now() - started)];
}

function plural(n: number, word: string): string {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

/** Runs the test, reporting each step as it finishes. */
export async function runConnectionTest(key: string, report: (steps: TestStep[]) => void): Promise<void> {
  const steps: TestStep[] = [];
  const push = (step: TestStep) => {
    steps.push(step);
    report([...steps]);
  };
  const failed = (name: string, err: unknown, ms: number | null = null) =>
    push({ name, ok: false, detail: err instanceof Error ? err.message : String(err), ms });

  const session = new McpSession(key);
  try {
    try {
      const [init, ms] = await timed(() =>
        session.call("initialize", {
          protocolVersion: PROTOCOL,
          capabilities: {},
          clientInfo: { name: "omnisight-connection-test", version: "1" },
        }),
      );
      await session.notify("notifications/initialized");
      const [tools, resources] = await Promise.all([session.call("tools/list"), session.call("resources/list")]);
      const info = init.serverInfo as { name?: string; version?: string } | undefined;
      const toolCount = (tools.tools as unknown[] | undefined)?.length ?? 0;
      const resourceCount = (resources.resources as unknown[] | undefined)?.length ?? 0;
      push({
        name: "Connect",
        ok: true,
        detail: `reached ${info?.name ?? "the MCP server"} ${info?.version ?? ""}: it offers ${plural(toolCount, "tool")} and ${plural(resourceCount, "resource")}`,
        ms,
      });
    } catch (err) {
      failed("Connect", err);
      return;
    }

    let segmentId: number | null = null;
    try {
      const [found, ms] = await timed(async () =>
        toolOutcome(await session.call("tools/call", { name: "search_video_semantics", arguments: { query: SAMPLE_QUERY, k: 3 } })),
      );
      const results = (found.results as { segment_id: number }[] | undefined) ?? [];
      segmentId = results[0]?.segment_id ?? null;
      push({ name: "search_video_semantics", ok: true, detail: `found ${plural(results.length, "matching moment")} for "${SAMPLE_QUERY}"`, ms });
    } catch (err) {
      failed("search_video_semantics", err);
    }

    if (segmentId === null) {
      push({ name: "analyze_temporal_action", ok: null, detail: "not tried: the search gave no moment to analyse", ms: null });
    } else {
      try {
        const id = segmentId;
        const [analysis, ms] = await timed(async () =>
          toolOutcome(await session.call("tools/call", { name: "analyze_temporal_action", arguments: { segment_id: id } })),
        );
        const neighbours = (analysis.neighbours as unknown[] | undefined)?.length ?? 0;
        const note = analysis.forecast ? "a forecast" : `no forecast (${String(analysis.forecast_note ?? "none")})`;
        push({ name: "analyze_temporal_action", ok: true, detail: `analysed moment ${id}: ${plural(neighbours, "frame")} around it, ${note}`, ms });
      } catch (err) {
        failed("analyze_temporal_action", err);
      }
    }

    try {
      const [listed, ms] = await timed(async () =>
        toolOutcome(await session.call("tools/call", { name: "get_predictive_alerts", arguments: { limit: 5 } })),
      );
      push({ name: "get_predictive_alerts", ok: true, detail: `listed ${plural((listed.alerts as unknown[] | undefined)?.length ?? 0, "alert")}`, ms });
    } catch (err) {
      failed("get_predictive_alerts", err);
    }

    try {
      const [read, ms] = await timed(() => session.call("resources/read", { uri: "alerts://live" }));
      const text = (read.contents as { text?: string }[] | undefined)?.[0]?.text ?? "{}";
      const count = (JSON.parse(text) as { alerts?: unknown[] }).alerts?.length ?? 0;
      push({ name: "alerts://live", ok: true, detail: `read the live alerts once: ${plural(count, "alert")} (agents subscribe to it)`, ms });
    } catch (err) {
      failed("alerts://live", err);
    }
  } finally {
    await session.close();
  }
}
