const DEFAULT_BASE_URL = 'http://127.0.0.1:8000';

export function getBaseUrl(): string {
  return localStorage.getItem('hub_backend_url') || DEFAULT_BASE_URL;
}

export function setBaseUrl(url: string) {
  localStorage.setItem('hub_backend_url', url);
}

export function getAgentKey(): string {
  return (import.meta.env.VITE_AGENT_KEY as string) || '';
}


export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const baseUrl = getBaseUrl();
  const url = `${baseUrl}${path.startsWith('/') ? path : `/${path}`}`;
  const key = getAgentKey();

  const headers = new Headers(options.headers);
  if (key) {
    headers.set('X-Agent-Key', key);
  }
  headers.set('Content-Type', 'application/json');

  const response = await fetch(url, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let errorMessage = `HTTP error ${response.status}`;
    try {
      const errorData = await response.json();
      errorMessage = errorData.detail || errorData.message || errorMessage;
    } catch {
      // Ignore JSON parse error if body is not JSON
    }
    throw new Error(errorMessage);
  }

  return response.json() as Promise<T>;
}
