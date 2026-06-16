/**
 * atlas-console — global browser-error capture for the Atlas console UI.
 *
 * Installs three listeners on the window that forward unhandled JS errors,
 * unhandled promise rejections, and console.error calls to POST /api/atlas/errors
 * so they survive page refreshes and are visible in the AtlasConsole drawer.
 *
 * Call installAtlasErrorCapture(sessionId) once on app mount.
 * The _capturing guard prevents infinite recursion when a POST itself fails.
 *
 * 2026-06-16 comprehensive-error cycle additions:
 *   - severity classification (warn / error / fatal) via regex on the
 *     message prefix so React deprecation warnings don't crowd real bugs.
 *   - React component stack: when console.error receives a second
 *     argument shaped like a React component stack ("\n    at NodeStudio"),
 *     append it to the captured JS stack so the trace points at React
 *     elements, not just module URLs.
 *   - Breadcrumb ring buffer: noteSagEvent(seq) keeps the last 10 SAG
 *     sequence numbers from this session. They go with every error POST so
 *     each error row carries the context of what happened just before.
 */

import { recordError } from '../api/atlas';
import type { ErrorSeverity } from '../api/atlas';

let _capturing = false;
let _sessionId = '';
// Per-type cooldown: don't POST the same error_type + message more than once
// per 10 seconds to avoid flooding the backend during runaway render loops.
const _lastSeen = new Map<string, number>();
const COOLDOWN_MS = 10_000;

// ── Breadcrumb ring buffer ───────────────────────────────────────────────
// useSAGEvents (or any other event source) calls noteSagEvent(seq) on each
// new event. We keep the last RING_SIZE; each error POST attaches a copy.
const RING_SIZE = 10;
const _eventRing: number[] = [];

/** Push a SAG event sequence onto the breadcrumb ring buffer. */
export function noteSagEvent(sequence: number): void {
  if (!Number.isFinite(sequence)) return;
  _eventRing.push(Math.trunc(sequence));
  if (_eventRing.length > RING_SIZE) _eventRing.shift();
}

// ── Severity classification ──────────────────────────────────────────────
// Regex prefix match on the message. "Warning:" → warn (React + browser
// deprecation warnings). "Maximum update depth" and other React fatal-class
// → fatal. Default → error.
function classifySeverity(message: string): ErrorSeverity {
  if (/^Warning:/i.test(message)) return 'warn';
  if (
    /Maximum update depth|Rendered (more|fewer) hooks|Internal React error/.test(
      message,
    )
  ) {
    return 'fatal';
  }
  return 'error';
}

// ── React component-stack detection ──────────────────────────────────────
// React 19 passes its component stack as a separate argument to
// console.error, formatted like "\n    at NodeStudio\n    at StudioPane".
function looksLikeComponentStack(arg: unknown): arg is string {
  if (typeof arg !== 'string') return false;
  return /\n\s+at [A-Z][\w$]*/m.test(arg);
}

function safeRecord(
  error_type: string,
  message: string,
  stack_trace = '',
  studio_id = '',
  severity?: ErrorSeverity,
): void {
  if (_capturing) return;
  // Cooldown: deduplicate the same error within the same 10s window client-side
  // so a render loop doesn't generate thousands of POSTs.
  const cooldownKey = `${error_type}\x00${message.slice(0, 120)}`;
  const now = Date.now();
  const last = _lastSeen.get(cooldownKey) ?? 0;
  if (now - last < COOLDOWN_MS) return;
  _lastSeen.set(cooldownKey, now);

  _capturing = true;
  // Snapshot the ring buffer so concurrent additions don't leak into the POST.
  const recent_event_sequences = _eventRing.slice();
  const effective_severity = severity ?? classifySeverity(message);
  recordError({
    error_type,
    message,
    studio_id,
    session_id: _sessionId,
    stack_trace,
    severity: effective_severity,
    recent_event_sequences,
  })
    .catch(() => {
      // swallow — Atlas backend may be down; don't loop
    })
    .finally(() => {
      _capturing = false;
    });
}

export function installAtlasErrorCapture(sessionId: string): void {
  _sessionId = sessionId;

  const prevOnerror = window.onerror;
  window.onerror = (msg, src, line, col, err) => {
    safeRecord(
      'browser.uncaught_error',
      String(msg),
      err?.stack ?? `${src ?? ''}:${line ?? 0}:${col ?? 0}`,
    );
    return typeof prevOnerror === 'function'
      ? prevOnerror(msg, src, line, col, err)
      : false;
  };

  const prevRejection = window.onunhandledrejection;
  window.onunhandledrejection = (ev: PromiseRejectionEvent) => {
    const err = ev.reason;
    const message =
      err instanceof Error ? err.message : String(err ?? 'Unhandled rejection');
    const stack = err instanceof Error ? (err.stack ?? '') : '';
    safeRecord('browser.unhandled_rejection', message, stack);
    if (typeof prevRejection === 'function') prevRejection.call(window, ev);
  };

  const origError = console.error.bind(console);
  console.error = (...args: unknown[]) => {
    origError(...args);
    const err = args.find((a): a is Error => a instanceof Error);
    // First arg is normally the message string. Skip strings that look
    // like React component stacks (they show up as their own arg).
    const msg = args
      .filter((a) => !looksLikeComponentStack(a))
      .map((a) => (a instanceof Error ? a.message : String(a)))
      .join(' ');
    if (msg.length === 0) return;

    // Capture a real call stack via new Error() — React passes the error
    // message as a string (not an Error object), so without this we'd have
    // no trace to identify which component fired the warning.
    let stack = err?.stack ?? new Error('(captured)').stack ?? '';

    // React 19 sometimes passes a component stack as a separate string
    // arg ("\n    at NodeStudio\n    at StudioPane"). Append it so the
    // stored trace shows React elements, not just bundled module URLs.
    const componentStack = args.find((a) => looksLikeComponentStack(a));
    if (typeof componentStack === 'string') {
      stack = `${stack}\n--- React component stack ---${componentStack}`;
    }

    safeRecord('browser.console_error', msg, stack);
  };
}

/** Explicit one-shot log — call from catch blocks in studio code. */
export function logAtlasError(
  error_type: string,
  err: unknown,
  studio_id = '',
): void {
  const message = err instanceof Error ? err.message : String(err);
  const stack = err instanceof Error ? (err.stack ?? '') : '';
  safeRecord(error_type, message, stack, studio_id);
}
