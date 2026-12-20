"use client";

import { type FormEvent, useCallback, useEffect, useState, useSyncExternalStore } from "react";

import { useAuth } from "@/lib/auth-context";
import { ApiError } from "@/lib/api-client";

import { type ApiKey, type CreatedKey, createKey, listKeys, listLog, type RequestLogRow, revokeKey, type Scope } from "./api";
import { Capabilities, ConnectHowTo } from "./capabilities";
import { runConnectionTest, SAMPLE_QUERY, type TestStep } from "./mcp-test";

// The Integrations page (OMNI-1504, D-73; FR-8): the keys outside AI agents connect with, what each may do and
// when it last called, creating and revoking them, the agents' recent calls, a connection test and plain
// documentation of the four capabilities. Admins only (`GET /nav`; the API refuses everyone else too).

const LOG_POLL_MS = 5_000;

const CONTROL =
  "h-9 rounded-md border border-ns-line-strong bg-ns-ground px-2.5 text-sm text-ns-text outline-none [color-scheme:dark] focus-visible:ring-2 focus-visible:ring-ns-accent";
const BUTTON =
  "inline-flex h-9 items-center rounded-md border border-ns-line-strong px-3.5 text-sm text-ns-soft no-underline outline-none transition hover:bg-ns-raised hover:text-ns-text focus-visible:ring-2 focus-visible:ring-ns-accent disabled:opacity-50";
const CONFIRM =
  "h-9 rounded-md bg-ns-accent px-3.5 text-sm font-medium text-ns-accent-ink outline-none transition hover:bg-ns-accent-hover focus-visible:ring-2 focus-visible:ring-ns-accent focus-visible:ring-offset-2 focus-visible:ring-offset-ns-ground disabled:opacity-50";
const DANGER =
  "h-9 rounded-md border border-ns-fault/60 px-3.5 text-sm text-ns-fault outline-none transition hover:bg-ns-fault/10 focus-visible:ring-2 focus-visible:ring-ns-accent disabled:opacity-50";
const PANEL = "space-y-4 rounded-lg border border-ns-line bg-ns-panel p-5";

const SCOPES: { scope: Scope; label: string; gives: string }[] = [
  { scope: "search", label: "Search", gives: "search_video_semantics" },
  { scope: "analyze", label: "Analyse a moment", gives: "analyze_temporal_action" },
  { scope: "alerts:read", label: "Read alerts", gives: "get_predictive_alerts" },
  { scope: "alerts:stream", label: "Live alerts", gives: "alerts://live" },
];

const relative = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });

function ago(iso: string | null, now: number): string {
  if (iso === null) return "never";
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
  const abs = Math.abs(seconds);
  if (abs < 60) return relative.format(seconds, "second");
  if (abs < 3600) return relative.format(Math.round(seconds / 60), "minute");
  if (abs < 86_400) return relative.format(Math.round(seconds / 3600), "hour");
  return relative.format(Math.round(seconds / 86_400), "day");
}

function clock(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: "short", timeStyle: "medium" });
}

function noSubscription(): () => void {
  return () => {};
}

function message(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}

// A clock that ticks, so "2 minutes ago" stays true while the page is open.
function useNow(ms = 15_000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), ms);
    return () => window.clearInterval(timer);
  }, [ms]);
  return now;
}

function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2_000);
    } catch {
      setCopied(false);
    }
  }
  return (
    <button type="button" onClick={copy} className={BUTTON}>
      {copied ? "Copied" : label}
    </button>
  );
}

function ScopeChips({ scopes }: { scopes: Scope[] }) {
  return (
    <span className="flex flex-wrap gap-1">
      {scopes.map((scope) => (
        <code key={scope} className="rounded border border-ns-line px-1.5 text-xs text-ns-soft">
          {scope}
        </code>
      ))}
    </span>
  );
}

function NewKey({ created, onTest, onDone }: { created: CreatedKey; onTest: () => void; onDone: () => void }) {
  return (
    <div role="status" className="space-y-3 rounded-lg border border-ns-attention/60 bg-ns-attention/10 p-4">
      <p className="font-medium">Key &ldquo;{created.name}&rdquo; created. Copy it now: it is shown only this once.</p>
      <div className="flex flex-wrap items-center gap-2">
        <code className="min-w-0 flex-1 overflow-x-auto rounded-md border border-ns-line bg-ns-ground px-3 py-2 font-mono text-sm break-all text-ns-text">
          {created.key}
        </code>
        <CopyButton text={created.key} />
        <button type="button" onClick={onTest} className={BUTTON}>
          Test this key
        </button>
        <button type="button" onClick={onDone} className={BUTTON}>
          Done
        </button>
      </div>
      <p className="text-sm text-ns-muted">
        Only its fingerprint is stored. If it is lost, revoke it and create another.
      </p>
    </div>
  );
}

function CreateKeyForm({ onCreated }: { onCreated: (key: CreatedKey) => void }) {
  const [name, setName] = useState("");
  const [scopes, setScopes] = useState<Scope[]>(SCOPES.map((s) => s.scope));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function toggle(scope: Scope) {
    setScopes((current) => (current.includes(scope) ? current.filter((s) => s !== scope) : [...current, scope]));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onCreated(await createKey(name.trim(), scopes));
      setName("");
    } catch (err) {
      setError(message(err, "could not create the key"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 border-t border-ns-line pt-4">
      <h3 className="font-semibold">Create a key</h3>
      <label className="flex flex-wrap items-center gap-2">
        <span className="w-28 text-ns-soft">Name</span>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          maxLength={100}
          required
          placeholder="e.g. Claude, night-shift assistant"
          className={`${CONTROL} w-80 max-w-full`}
        />
      </label>
      <fieldset className="flex flex-wrap items-start gap-2">
        <legend className="sr-only">Scopes</legend>
        <span aria-hidden="true" className="w-28 pt-1 text-ns-soft">
          May use
        </span>
        <div className="flex flex-wrap gap-x-5 gap-y-2">
          {SCOPES.map((s) => (
            <label key={s.scope} className="flex items-start gap-2">
              <input
                type="checkbox"
                checked={scopes.includes(s.scope)}
                onChange={() => toggle(s.scope)}
                className="mt-1 accent-ns-accent"
              />
              <span>
                {s.label}
                <span className="block font-mono text-xs text-ns-muted">{s.gives}</span>
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="flex flex-wrap items-center gap-3">
        <span className="w-28" />
        <button type="submit" disabled={busy || scopes.length === 0 || name.trim() === ""} className={CONFIRM}>
          Create key
        </button>
        <span className="text-sm text-ns-muted">The key acts as you: it never sees more than you can.</span>
      </div>
      {scopes.length === 0 && <p className="text-sm text-ns-attention">Choose at least one thing the key may use.</p>}
      {error && <p className="text-sm text-ns-fault">{error}</p>}
    </form>
  );
}

function KeyRow({ apiKey, now, onRevoked }: { apiKey: ApiKey; now: number; onRevoked: () => void }) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const revoked = apiKey.revoked_at !== null;

  async function revoke() {
    setBusy(true);
    setError(null);
    try {
      await revokeKey(apiKey.id);
      onRevoked();
    } catch (err) {
      setError(message(err, "could not revoke the key"));
    } finally {
      setBusy(false);
      setConfirming(false);
    }
  }

  return (
    <tr className={`border-t border-ns-line align-top ${revoked ? "text-ns-muted" : ""}`}>
      <td className="py-2.5 pr-4">
        <p className={revoked ? "" : "font-medium"}>{apiKey.name}</p>
        <p className="text-xs text-ns-muted">
          acts as {apiKey.user_email} ({apiKey.user_role})
        </p>
      </td>
      <td className="py-2.5 pr-4">
        <ScopeChips scopes={apiKey.scopes} />
      </td>
      <td className="py-2.5 pr-4" title={apiKey.last_used_at ? clock(apiKey.last_used_at) : undefined}>
        {ago(apiKey.last_used_at, now)}
      </td>
      <td className="py-2.5 pr-4" title={clock(apiKey.created_at)}>
        {ago(apiKey.created_at, now)}
      </td>
      <td className="py-2.5 text-right">
        {revoked ? (
          <span title={clock(apiKey.revoked_at as string)}>Revoked {ago(apiKey.revoked_at, now)}</span>
        ) : confirming ? (
          <span className="inline-flex flex-wrap justify-end gap-2">
            <button type="button" disabled={busy} onClick={revoke} className={DANGER}>
              Revoke now
            </button>
            <button type="button" disabled={busy} onClick={() => setConfirming(false)} className={BUTTON}>
              Keep
            </button>
          </span>
        ) : (
          <button type="button" onClick={() => setConfirming(true)} className={BUTTON}>
            Revoke
          </button>
        )}
        {error && <p className="mt-1 text-sm text-ns-fault">{error}</p>}
      </td>
    </tr>
  );
}

function Keys({ keys, error, now, onChanged, onCreated }: {
  keys: ApiKey[] | null;
  error: string | null;
  now: number;
  onChanged: () => void;
  onCreated: (key: CreatedKey) => void;
}) {
  const active = keys?.filter((k) => k.revoked_at === null).length ?? 0;
  return (
    <section aria-labelledby="keys-heading" className={PANEL}>
      <div>
        <h2 id="keys-heading" className="text-lg font-semibold">
          Keys
        </h2>
        <p className="text-sm text-ns-muted">
          {keys === null ? "Loading…" : `${active} active, ${keys.length - active} revoked. A revoked key is refused on its very next call.`}
        </p>
      </div>
      {error && <p className="text-sm text-ns-fault">{error}</p>}
      {keys !== null && keys.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-ns-muted">
              <tr>
                <th className="pb-2 font-normal">Name</th>
                <th className="pb-2 font-normal">May use</th>
                <th className="pb-2 font-normal">Last called</th>
                <th className="pb-2 font-normal">Created</th>
                <th className="pb-2 font-normal">
                  <span className="sr-only">Revoke</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {keys.map((k) => (
                <KeyRow key={k.id} apiKey={k} now={now} onRevoked={onChanged} />
              ))}
            </tbody>
          </table>
        </div>
      )}
      {keys !== null && keys.length === 0 && <p className="text-ns-soft">No keys yet: no agent can connect.</p>}
      <CreateKeyForm onCreated={onCreated} />
    </section>
  );
}

function StepMark({ ok }: { ok: boolean | null }) {
  if (ok === null) return <span className="text-ns-muted">–</span>;
  return ok ? <span className="text-ns-live">✓</span> : <span className="text-ns-fault">✕</span>;
}

function ConnectionTest({ keyText, setKeyText }: { keyText: string; setKeyText: (key: string) => void }) {
  const [steps, setSteps] = useState<TestStep[] | null>(null);
  const [running, setRunning] = useState(false);
  const [shown, setShown] = useState(false);

  async function run(event: FormEvent) {
    event.preventDefault();
    setRunning(true);
    setSteps([]);
    try {
      await runConnectionTest(keyText.trim(), setSteps);
    } finally {
      setRunning(false);
    }
  }

  const passed = steps?.filter((s) => s.ok === true).length ?? 0;
  const failed = steps?.filter((s) => s.ok === false).length ?? 0;

  return (
    <section aria-labelledby="test-heading" id="connection-test" className={PANEL}>
      <div>
        <h2 id="test-heading" className="text-lg font-semibold">
          Connection test
        </h2>
        <p className="text-sm text-ns-muted">
          Calls each capability through the MCP endpoint with a key, as an agent would: it searches for &ldquo;{SAMPLE_QUERY}&rdquo;,
          analyses the first moment found, lists the alerts and reads the live alerts. These calls are logged and count
          towards the key&rsquo;s limit.
        </p>
      </div>
      <form onSubmit={run} className="flex flex-wrap items-center gap-2">
        <label className="sr-only" htmlFor="test-key">
          Key
        </label>
        <input
          id="test-key"
          type={shown ? "text" : "password"}
          value={keyText}
          onChange={(e) => setKeyText(e.target.value)}
          placeholder="osk_…"
          autoComplete="off"
          spellCheck={false}
          className={`${CONTROL} w-[28rem] max-w-full font-mono`}
        />
        <button type="button" onClick={() => setShown((s) => !s)} className={BUTTON}>
          {shown ? "Hide" : "Show"}
        </button>
        <button type="submit" disabled={running || !keyText.trim().startsWith("osk_")} className={CONFIRM}>
          {running ? "Testing…" : "Run test"}
        </button>
      </form>
      {steps !== null && steps.length > 0 && (
        <div className="space-y-2">
          <ul className="divide-y divide-ns-line rounded-md border border-ns-line">
            {steps.map((step) => (
              <li key={step.name} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 px-3 py-2 text-sm">
                <StepMark ok={step.ok} />
                <span className="w-56 font-mono">{step.name}</span>
                <span className={`min-w-0 flex-1 ${step.ok === false ? "text-ns-fault" : "text-ns-soft"}`}>{step.detail}</span>
                {step.ms !== null && <span className="text-ns-muted">took {step.ms} ms</span>}
              </li>
            ))}
          </ul>
          {!running && (
            <p className={failed === 0 ? "text-ns-live" : "text-ns-attention"}>
              {failed === 0
                ? `All ${passed} checks passed: an agent with this key can connect.`
                : `${failed} of ${steps.length} checks refused or failed; each says why. A refusal is right when the key lacks that scope.`}
            </p>
          )}
        </div>
      )}
    </section>
  );
}

function statusStyle(status: number): string {
  if (status < 300) return "text-ns-live";
  if (status === 401 || status === 403) return "text-ns-fault";
  return "text-ns-attention";
}

function statusWord(status: number): string {
  if (status < 300) return "ok";
  if (status === 401) return "bad key";
  if (status === 403) return "refused";
  if (status === 429) return "limited";
  if (status === 404) return "not found";
  if (status === 422) return "bad arguments";
  return "failed";
}

function RequestLog({ keys, now }: { keys: ApiKey[] | null; now: number }) {
  const [keyId, setKeyId] = useState<number | null>(null);
  const [rows, setRows] = useState<RequestLogRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    listLog(keyId)
      .then((r) => {
        setRows(r);
        setError(null);
      })
      .catch((err) => setError(message(err, "could not load the log")));
  }, [keyId]);

  useEffect(() => {
    load();
    const timer = window.setInterval(load, LOG_POLL_MS);
    return () => window.clearInterval(timer);
  }, [load]);

  const refused = rows?.filter((r) => r.status >= 400).length ?? 0;

  return (
    <section aria-labelledby="log-heading" className={PANEL}>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id="log-heading" className="text-lg font-semibold">
            Recent calls
          </h2>
          <p className="text-sm text-ns-muted">
            Every call an agent made, refused ones too, newest first.
            {rows !== null && rows.length > 0 && ` ${refused} of the last ${rows.length} refused or failed.`}
          </p>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <span className="text-ns-soft">Key</span>
          <select
            value={keyId ?? ""}
            onChange={(e) => setKeyId(e.target.value === "" ? null : Number(e.target.value))}
            className={CONTROL}
          >
            <option value="">All keys</option>
            {keys?.map((k) => (
              <option key={k.id} value={k.id}>
                {k.name}
                {k.revoked_at ? " (revoked)" : ""}
              </option>
            ))}
          </select>
        </label>
      </div>
      {error && <p className="text-sm text-ns-fault">{error}</p>}
      {rows !== null && rows.length === 0 && <p className="text-ns-soft">No calls yet.</p>}
      {rows !== null && rows.length > 0 && (
        <div className="max-h-[28rem] overflow-auto">
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 bg-ns-panel text-xs text-ns-muted">
              <tr>
                <th className="pb-2 font-normal">When</th>
                <th className="pb-2 font-normal">Key</th>
                <th className="pb-2 font-normal">Called</th>
                <th className="pb-2 font-normal">Arguments</th>
                <th className="pb-2 font-normal">Answer</th>
                <th className="pb-2 text-right font-normal">Took</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} className="border-t border-ns-line align-top">
                  <td className="py-2 pr-4 whitespace-nowrap" title={clock(r.at)}>
                    {ago(r.at, now)}
                  </td>
                  <td className="py-2 pr-4">{r.key_name ?? <span className="text-ns-muted">unknown key</span>}</td>
                  <td className="py-2 pr-4 font-mono">{r.tool}</td>
                  <td className="max-w-[22rem] py-2 pr-4 font-mono break-all text-ns-soft">{r.args_summary ?? "–"}</td>
                  <td className={`py-2 pr-4 whitespace-nowrap ${statusStyle(r.status)}`}>
                    {r.status} {statusWord(r.status)}
                  </td>
                  <td className="py-2 text-right whitespace-nowrap text-ns-muted">{Math.round(r.latency_ms)} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default function IntegrationsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const now = useNow();
  const [keys, setKeys] = useState<ApiKey[] | null>(null);
  const [keysError, setKeysError] = useState<string | null>(null);
  const [created, setCreated] = useState<CreatedKey | null>(null);
  const [testKey, setTestKey] = useState("");
  // The MCP endpoint on the origin this page was opened from (the server render cannot know it).
  const endpoint = useSyncExternalStore(
    noSubscription,
    () => `${window.location.origin}/mcp`,
    () => "https://localhost/mcp",
  );

  const loadKeys = useCallback(() => {
    listKeys()
      .then((k) => {
        setKeys(k);
        setKeysError(null);
      })
      .catch((err) => setKeysError(message(err, "could not load the keys")));
  }, []);

  useEffect(() => {
    if (isAdmin) loadKeys();
  }, [isAdmin, loadKeys]);

  // "Last called" moves while agents work: the list is asked again with the log.
  useEffect(() => {
    if (!isAdmin) return;
    const timer = window.setInterval(loadKeys, LOG_POLL_MS);
    return () => window.clearInterval(timer);
  }, [isAdmin, loadKeys]);

  function onCreated(key: CreatedKey) {
    setCreated(key);
    loadKeys();
  }

  function testCreated() {
    if (created) setTestKey(created.key);
    document.getElementById("connection-test")?.scrollIntoView({ behavior: "smooth" });
  }

  return (
    <main className="min-h-full space-y-5 bg-ns-ground px-8 pt-7 pb-10 font-console text-[15px] leading-normal text-ns-text tabular-nums [color-scheme:dark]">
      <div>
        <h1 className="text-2xl leading-tight font-semibold">Integrations</h1>
        <p className="mt-1 text-ns-muted">
          Outside AI agents use OmniSight over MCP with a key: search the footage, analyse a moment, read the alerts
          and be told of new ones.
        </p>
      </div>

      {user !== null && !isAdmin && <p className="text-ns-soft">Only admins manage integrations.</p>}

      {isAdmin && (
        <>
          <section aria-labelledby="endpoint-heading" className={PANEL}>
            <div className="flex flex-wrap items-center gap-3">
              <h2 id="endpoint-heading" className="text-lg font-semibold">
                Endpoint
              </h2>
              <code className="rounded-md border border-ns-line bg-ns-ground px-3 py-1.5 font-mono text-sm">{endpoint}</code>
              <CopyButton text={endpoint} />
            </div>
            <ConnectHowTo endpoint={endpoint} />
          </section>

          {created && <NewKey created={created} onTest={testCreated} onDone={() => setCreated(null)} />}

          <Keys keys={keys} error={keysError} now={now} onChanged={loadKeys} onCreated={onCreated} />

          <ConnectionTest keyText={testKey} setKeyText={setTestKey} />

          <RequestLog keys={keys} now={now} />

          <section aria-labelledby="capabilities-heading" className="space-y-3">
            <div>
              <h2 id="capabilities-heading" className="text-lg font-semibold">
                What an agent can use
              </h2>
              <p className="text-sm text-ns-muted">Three tools and one live resource. Each needs its scope on the key.</p>
            </div>
            <Capabilities />
          </section>
        </>
      )}
    </main>
  );
}
