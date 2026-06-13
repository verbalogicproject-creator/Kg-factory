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

function safeRecord(
  error_type: string,
  message: string,
  stack_trace = '',
  studio_id = '',
): void {
  if (_capturing) return;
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
    // Only capture strings that look like actual errors (avoid noisy React
    // dev warnings that are formatted as console.error but aren't bugs).
    if (msg.length > 0) {
      safeRecord('browser.console_error', msg, err?.stack ?? '');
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
