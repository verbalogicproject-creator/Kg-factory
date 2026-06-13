/**
 * atlas-console — global browser-error capture for the Atlas console UI.
 *
 * Installs three listeners on the window that forward unhandled JS errors,
 * unhandled promise rejections, and console.error calls to POST /api/atlas/errors
 * so they survive page refreshes and are visible in the AtlasConsole drawer.
 *
 * Call installAtlasErrorCapture(sessionId) once on app mount.
 * The _capturing guard prevents infinite recursion when a POST itself fails.
 */

import { recordError } from '../api/atlas';

let _capturing = false;
let _sessionId = '';
// Per-type cooldown: don't POST the same error_type + message more than once
// per 10 seconds to avoid flooding the backend during runaway render loops.
const _lastSeen = new Map<string, number>();
const COOLDOWN_MS = 10_000;

function safeRecord(
  error_type: string,
  message: string,
  stack_trace = '',
  studio_id = '',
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
  recordError({ error_type, message, studio_id, session_id: _sessionId, stack_trace })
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
    const msg = args
      .map((a) => (a instanceof Error ? a.message : String(a)))
      .join(' ');
    if (msg.length > 0) {
      // Capture a real call stack via new Error() — React passes the error
      // message as a string (not an Error object), so without this we'd have
      // no trace to identify which component fired the warning.
      const stack = err?.stack ?? new Error('(captured)').stack ?? '';
      safeRecord('browser.console_error', msg, stack);
    }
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
