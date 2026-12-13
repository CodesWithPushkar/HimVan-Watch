export const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

export interface AlertItem {
  id: number;
  type: string;
  ref_table: string;
  ref_id: number;
  division_id: number | null;
  priority_score: number;
  reasons: string[];
  status: string;
  assigned_to: number | null;
  escalation_level: number;
  acknowledged_at: string | null;
  created_at: string | null;
  updated_at: string | null;
  evidence_urls: string[];
  evidence_sha256: string | null;
  location_redacted: boolean;
  geom: GeoJSON.Geometry | null;
  area_ha?: number;
  confidence?: string;
  conf_score?: number;
  sources?: string[];
  cause?: string;
  cause_probs?: Record<string, number>;
  uncertainty?: number;
  scene_ids?: string[];
  evidence?: Record<string, unknown>;
  hotspot_count?: number;
  max_frp?: number;
  forest_likelihood?: number;
  size_class?: string;
  fire_status?: string;
}

export interface SourceStatus {
  source: string;
  status: string;
  last_success: string | null;
  age_minutes: number | null;
  consecutive_failures: number;
  last_error: string | null;
  stale: boolean;
}

async function apiFetch<T>(path: string, init: RequestInit = {}, token?: string | null): Promise<T> {
  const headers = new Headers(init.headers);
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers, cache: 'no-store' });
  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new Error(`API ${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  login: (email: string, password: string) =>
    apiFetch<{ access_token: string; user: { id: number; name: string; role: string; division_id: number | null; email: string; language: string } }>(
      '/auth/login',
      { method: 'POST', body: JSON.stringify({ email, password }) },
    ),
  me: (token: string) => apiFetch<{ id: number; name: string; role: string; division_id: number | null; email: string; language: string }>('/me', {}, token),
  kpis: () => apiFetch<Record<string, unknown>>('/stats/kpis'),
  trends: () => apiFetch<{ daily_alerts: Array<Record<string, unknown>>; by_division: Array<Record<string, unknown>> }>('/stats/trends'),
  models: () => apiFetch<{ models: Array<Record<string, unknown>> }>('/stats/models'),
  notifications: () => apiFetch<{ items: Array<Record<string, unknown>> }>('/notifications'),
  alerts: (params: Record<string, string> = {}, token?: string | null) => {
    const qs = new URLSearchParams(params).toString();
    return apiFetch<{ items: AlertItem[]; count: number }>(`/alerts${qs ? `?${qs}` : ''}`, {}, token);
  },
  alertDetail: (id: number, token?: string | null) => apiFetch<AlertItem>(`/alerts/${id}`, {}, token),
  alertTimeline: (id: number) => apiFetch<{ alert_id: number; events: Array<{ id: number; at: string; actor: string; action: string; detail: Record<string, unknown> }> }>(`/alerts/${id}/timeline`),
  assignAlert: (id: number, userId: number, token: string) =>
    apiFetch<AlertItem>(`/alerts/${id}/assign`, { method: 'POST', body: JSON.stringify({ user_id: userId }) }, token),
  ackAlert: (id: number, token: string) =>
    apiFetch<AlertItem>(`/alerts/${id}/ack`, { method: 'POST' }, token),
  verifyAlert: (id: number, verdict: string, cause: string | undefined, notes: string | undefined, token: string) =>
    apiFetch<AlertItem>(`/alerts/${id}/verify`, { method: 'POST', body: JSON.stringify({ verdict, cause, notes }) }, token),
  dispatchAction: (id: number, mode: 'alert' | 'call', recipientName: string, recipientPhone: string, message: string, token?: string | null) =>
    apiFetch<{ status: string; channel: string; alert_id: number; at: string }>(
      `/alerts/${id}/dispatch`,
      { method: 'POST', body: JSON.stringify({ mode, recipient_name: recipientName, recipient_phone: recipientPhone, message }) },
      token,
    ),
  layer: (name: string, token?: string | null) =>
    apiFetch<{ type: 'FeatureCollection'; layer: string; count: number; freshness: Record<string, SourceStatus>; features: GeoJSON.Feature[] }>(`/layers/${name}`, {}, token),
  sources: () => apiFetch<{ sources: SourceStatus[] }>('/status/sources'),
  deepHealth: () => apiFetch<Record<string, unknown>>('/health/deep'),
  adminConfig: (token: string) => apiFetch<{ config_hash: string; configs: Record<string, unknown> }>('/admin/config', {}, token),
  thresholdProposals: (token: string) => apiFetch<{ items: Array<Record<string, unknown>> }>('/admin/threshold-proposals', {}, token),
  decideProposal: (id: number, decision: 'approved' | 'rejected', token: string) =>
    apiFetch<Record<string, unknown>>(`/admin/threshold-proposals/${id}`, { method: 'POST', body: JSON.stringify({ decision }) }, token),
  suppressionZones: () => apiFetch<{ items: Array<Record<string, unknown>> }>('/admin/suppression-zones'),
  triggerJob: (name: string, token: string) => apiFetch<Record<string, unknown>>(`/admin/jobs/${name}/run`, { method: 'POST' }, token),
  regenSeries: (siteId: number) => apiFetch<Record<string, unknown>>(`/regen/sites/${siteId}/series`),
  submitFieldReport: (formData: FormData, token: string) =>
    apiFetch<Record<string, unknown>>('/field/reports', { method: 'POST', body: formData }, token),
};
