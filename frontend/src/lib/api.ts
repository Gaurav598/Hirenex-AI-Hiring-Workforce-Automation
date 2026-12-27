function getApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_URL) {
    return process.env.NEXT_PUBLIC_API_URL.replace(/\/$/, "");
  }
  return "http://localhost:8000";
}

export const API_BASE = getApiBase();

function authHeaders(): Record<string, string> {
  const token = process.env.NEXT_PUBLIC_API_AUTH_TOKEN;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(status: number, detail: unknown) {
    super(
      typeof detail === "string"
        ? detail
        : detail && typeof detail === "object"
          ? JSON.stringify(detail)
          : `Request failed (${status})`,
    );
    this.status = status;
    this.detail = detail;
  }
}

export function safeExternalUrl(url?: string | null): string | null {
  if (!url) return null;
  const trimmed = url.trim();
  if (trimmed.startsWith("https://") || trimmed.startsWith("http://")) {
    return trimmed;
  }
  return null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }
  if (!res.ok) {
    const detail =
      data && typeof data === "object" && "detail" in data
        ? (data as { detail: unknown }).detail
        : data || res.statusText;
    throw new ApiError(res.status, detail);
  }
  return data as T;
}

export async function downloadCsv(path: string, fallbackFilename: string): Promise<void> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { ...authHeaders() },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new ApiError(res.status, `Export failed (${res.status})`);
  }
  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const filename = match?.[1] || fallbackFilename;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: body !== undefined ? JSON.stringify(body) : undefined }),
  patch: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "PATCH", body: body !== undefined ? JSON.stringify(body) : undefined }),
  del: <T>(path: string) => request<T>(path, { method: "DELETE" }),
};

export type ParsedJD = {
  title_guess?: string;
  location_guess?: string;
  skills?: string[];
  min_years?: number | null;
  languages?: string[];
  shift?: string | null;
  must_haves?: string[];
  keywords?: string[];
};

export type Job = {
  id: number;
  title: string;
  company: string;
  location: string;
  description: string;
  employment_type: string;
  parsed: ParsedJD;
  candidate_count?: number;
  campaign_count?: number;
  created_at?: string;
};

export type Candidate = {
  id: number;
  job_id?: number | null;
  full_name: string;
  phone: string;
  email: string;
  headline: string;
  location: string;
  skills: string[];
  source: string;
  profile_url: string;
  status: string;
  score: number;
  notes?: string;
  match_reasons?: string[];
  created_at?: string;
  updated_at?: string | null;
};

export type Agent = {
  id: number;
  hunar_agent_id: string;
  name: string;
  kind: string;
  language: string;
  voice_persona: string;
  objective: string;
};

export type VoiceCall = {
  id: number;
  hunar_call_id: string;
  purpose: string;
  callee_name: string;
  mobile_number: string;
  status: string;
  result: Record<string, unknown>;
  recording_url: string;
  error_detail?: string;
  candidate?: Candidate | null;
  agent?: Agent | null;
  created_at?: string;
};

export type OutreachMessage = {
  id: number;
  campaign_id: number | null;
  candidate_id: number | null;
  candidate_name?: string | null;
  channel: string;
  body: string;
  status: string;
  error_detail?: string;
  created_at?: string;
};

export type OutreachCampaign = {
  id: number;
  job_id: number | null;
  name: string;
  agent_id: number | null;
  channels: string[];
  status: string;
  created_at?: string;
  call_count: number;
  message_count: number;
  sent_count: number;
  simulated_count: number;
  failed_count: number;
  calls?: VoiceCall[];
  messages?: OutreachMessage[];
};

export type Site = {
  id: number;
  code: string;
  name: string;
  city: string;
  landline: string;
  supervisor_name: string;
  supervisor_phone: string;
  present?: number | null;
  headcount?: number | null;
  attendance_pct?: number | null;
};

export type Worker = {
  id: number;
  employee_code: string;
  name: string;
  site_id: number;
  shift: string;
  spoken_pin: string;
  rfid: string;
  site?: Site | null;
};

export type SystemStatus = {
  hunar_configured: boolean;
  hunar_ok: boolean;
  hunar_error?: string | null;
  pdl_configured: boolean;
  apollo_configured: boolean;
  twilio_configured: boolean;
  smtp_configured: boolean;
  auth_enabled: boolean;
  webhook_signing_enabled: boolean;
  counts: {
    jobs: number;
    candidates: number;
    agents: number;
    calls: number;
    campaigns: number;
    messages: number;
    sites: number;
    workers: number;
    attendance_events: number;
  };
};
