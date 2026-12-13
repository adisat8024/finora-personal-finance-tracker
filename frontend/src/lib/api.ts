const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1';
export const apiUrl = (path: string) => `${API_BASE}${path}`;

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let refreshInFlight: Promise<boolean> | null = null;

export function getAccessToken(): string | null {
  return sessionStorage.getItem('wp_access_token');
}

export function setTokens(access: string, refresh: string) {
  sessionStorage.setItem('wp_access_token', access);
  sessionStorage.setItem('wp_refresh_token', refresh);
}

export function clearTokens() {
  sessionStorage.removeItem('wp_access_token');
  sessionStorage.removeItem('wp_refresh_token');
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const send = (token: string | null) => {
    const headers: Record<string, string> = {
      ...(typeof FormData !== 'undefined' && options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(options.headers as Record<string, string> | undefined),
    };
    if (token) headers.Authorization = `Bearer ${token}`;
    return fetch(apiUrl(path), { ...options, headers });
  };

  let res = await send(getAccessToken());
  if (res.status === 401 && !['/auth/login', '/auth/register', '/auth/refresh'].includes(path)) {
    const refresh = sessionStorage.getItem('wp_refresh_token');
    if (refresh) {
      refreshInFlight ??= fetch(apiUrl('/auth/refresh'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refresh }),
      })
        .then(async (response) => {
          if (!response.ok) return false;
          const tokens = await response.json() as { access_token: string; refresh_token: string };
          setTokens(tokens.access_token, tokens.refresh_token);
          return true;
        })
        .catch(() => false)
        .finally(() => { refreshInFlight = null; });
      if (await refreshInFlight) res = await send(getAccessToken());
      else clearTokens();
    }
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const json = await res.json();
      if (Array.isArray(json.detail)) {
        detail = json.detail.map((issue: { loc?: unknown[]; msg?: string }) => {
          const location = Array.isArray(issue.loc)
            ? issue.loc.filter((part) => part !== 'body').join('.')
            : '';
          return `${location ? `${location}: ` : ''}${issue.msg || 'Invalid value'}`;
        }).join('; ');
      } else if (typeof json.detail === 'string') {
        detail = json.detail;
      } else if (json.detail) {
        detail = JSON.stringify(json.detail);
      }
    } catch {
      // ignore non-json
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}
