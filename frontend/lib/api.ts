/**
 * DBAI typed REST API client.
 * All non-chat features (dashboards, causal chain, alerts, projects, charts, Whisper)
 * talk to the FastAPI backend directly via these typed helpers.
 */
import axios from "axios";

const BASE = process.env.NEXT_PUBLIC_DBAI_API_URL || "http://localhost:7089";

const http = axios.create({
  baseURL: BASE,
  headers: { "Content-Type": "application/json" },
  timeout: 60_000,
});

// ── Types ────────────────────────────────────────────────────────────────────

export interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
}

export interface Dashboard {
  id: string;
  name: string;
  description?: string;
  user_id: string;
  widgets: Widget[];
  filters?: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface Widget {
  id: string;
  title: string;
  type: "bar" | "line" | "pie" | "area" | "donut" | "scatter" | "kpi" | "table";
  query: string;
  db_connection_id?: string;
  position: { x: number; y: number; w: number; h: number };
  data?: unknown;
  chart_image?: string;
  ai_summary?: string;
  last_refreshed?: string;
}

export interface CreateDashboardPayload {
  name: string;
  description?: string;
  user_id: string;
}

export interface AddWidgetPayload {
  title: string;
  type: Widget["type"];
  query: string;
  db_connection_id?: string;
  position?: Partial<Widget["position"]>;
}

export interface CausalChainPayload {
  kpi_name: string;
  data_source: string;
  time_range: string;
  dimensions?: string[];
  user_context?: string;
  user_id: string;
}

export interface CausalChainResult {
  id: string;
  kpi_name: string;
  data_source: string;
  time_range: string;
  root_causes?: unknown;
  correlations?: unknown;
  time_series_analysis?: unknown;
  segment_contributions?: unknown;
  executive_summary?: string;
  created_at?: string;
}

export interface Alert {
  id: string;
  name: string;
  kpi_query: string;
  db_connection_id?: string;
  threshold: number;
  operator: "gt" | "lt" | "gte" | "lte" | "eq" | "ne";
  frequency_minutes: number;
  is_active: boolean;
  user_id: string;
  created_at?: string;
}

export interface Schedule {
  id: string;
  name: string;
  cron_expr: string;
  dashboard_id?: string;
  query?: string;
  db_connection_id?: string;
  user_id: string;
  is_active: boolean;
  created_at?: string;
}

export interface AlertEvent {
  id: string;
  alert_id: string;
  alert_name: string;
  value: number;
  threshold: number;
  operator: string;
  is_read: boolean;
  created_at: string;
}

export interface ChartRequest {
  chart_type: "bar" | "line" | "pie" | "area" | "donut" | "scatter";
  data: Array<Record<string, unknown>>;
  config?: {
    title?: string;
    x_label?: string;
    y_label?: string;
    color?: string;
    width?: number;
    height?: number;
  };
}

export interface ChartResponse {
  chart_type: string;
  json_data: unknown;
  image_base64: string;
}

export interface TranscriptionResponse {
  text: string;
  language?: string;
  duration?: number;
}

// ── Status ───────────────────────────────────────────────────────────────────

export const apiStatus = () =>
  http.get<{ status: string; message: string; version: string }>("/status");

// ── Whisper ──────────────────────────────────────────────────────────────────

export const transcribeAudio = async (
  audioBlob: Blob
): Promise<TranscriptionResponse> => {
  const form = new FormData();
  form.append("audio", audioBlob, "recording.webm");
  const res = await http.post<TranscriptionResponse>("/transcribe", form, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 120_000,
  });
  return res.data;
};

// ── Charts ───────────────────────────────────────────────────────────────────

export const generateChart = (payload: ChartRequest) =>
  http.post<ChartResponse>("/charts/generate", payload).then((r) => r.data);

// ── Dashboards ───────────────────────────────────────────────────────────────

export const listDashboards = (userId: string) =>
  http
    .get<Dashboard[]>("/dashboards", { params: { user_id: userId } })
    .then((r) => r.data);

export const getDashboard = (id: string) =>
  http.get<Dashboard>(`/dashboards/${id}`).then((r) => r.data);

export const createDashboard = (payload: CreateDashboardPayload) =>
  http.post<Dashboard>("/dashboards", payload).then((r) => r.data);

export const deleteDashboard = (id: string) =>
  http.delete(`/dashboards/${id}`).then((r) => r.data);

export const addWidget = (dashboardId: string, payload: AddWidgetPayload) =>
  http
    .post<Widget>(`/dashboards/${dashboardId}/widgets`, payload)
    .then((r) => r.data);

export const refreshWidget = (dashboardId: string, widgetId: string) =>
  http
    .post<Widget>(`/dashboards/${dashboardId}/widgets/${widgetId}/refresh`)
    .then((r) => r.data);

export const deleteWidget = (dashboardId: string, widgetId: string) =>
  http
    .delete(`/dashboards/${dashboardId}/widgets/${widgetId}`)
    .then((r) => r.data);

export const executeSql = (query: string, dbConnectionId?: string) =>
  http
    .post<{ columns: string[]; rows: unknown[][]; row_count: number }>(
      "/dashboards/sql-execute",
      { query, db_connection_id: dbConnectionId }
    )
    .then((r) => r.data);

// ── Causal Chain ─────────────────────────────────────────────────────────────

export const runCausalChain = (payload: CausalChainPayload) =>
  http
    .post<CausalChainResult>("/causal-chain/analyze", payload, {
      timeout: 180_000,
    })
    .then((r) => r.data);

export const getCausalChainHistory = (userId: string) =>
  http
    .get<CausalChainResult[]>("/causal-chain/history", {
      params: { user_id: userId },
    })
    .then((r) => r.data);

export const getCausalChainDetail = (id: string) =>
  http
    .get<CausalChainResult>(`/causal-chain/history/${id}`)
    .then((r) => r.data);

// ── Alerts ───────────────────────────────────────────────────────────────────

export const listAlerts = (userId: string) =>
  http
    .get<Alert[]>("/alerts", { params: { user_id: userId } })
    .then((r) => r.data);

export const createAlert = (
  payload: Omit<Alert, "id" | "created_at">
) =>
  http.post<Alert>("/alerts", payload).then((r) => r.data);

export const updateAlert = (id: string, payload: Partial<Alert>) =>
  http.put<Alert>(`/alerts/${id}`, payload).then((r) => r.data);

export const deleteAlert = (id: string) =>
  http.delete(`/alerts/${id}`).then((r) => r.data);

export const evaluateAlert = (id: string) =>
  http.post<{ triggered: boolean; value?: number }>(
    `/alerts/${id}/evaluate`
  ).then((r) => r.data);

export const getUnreadAlertEvents = (userId: string) =>
  http
    .get<AlertEvent[]>("/alerts/unread/events", { params: { user_id: userId } })
    .then((r) => r.data);

export const markAlertEventsRead = (eventIds: string[]) =>
  http.post("/alerts/events/mark-read", { event_ids: eventIds }).then((r) => r.data);

// ── Schedules ────────────────────────────────────────────────────────────────

export const listSchedules = (userId: string) =>
  http
    .get<Schedule[]>("/schedules", { params: { user_id: userId } })
    .then((r) => r.data);

export const createSchedule = (payload: Omit<Schedule, "id" | "created_at">) =>
  http.post<Schedule>("/schedules", payload).then((r) => r.data);

export const deleteSchedule = (id: string) =>
  http.delete(`/schedules/${id}`).then((r) => r.data);

// ── Projects ─────────────────────────────────────────────────────────────────

export interface Project {
  project_id: string;
  user_id: string;
  name: string;
  description?: string;
  file_text?: string;
  created_at?: string;
}

export const listProjects = (userId: string) =>
  http
    .get<Project[]>("/projects", { params: { user_id: userId } })
    .then((r) => r.data);

export const createProject = (
  userId: string,
  name: string,
  description?: string,
  fileText?: string
) =>
  http
    .post<Project>("/projects", {
      user_id: userId,
      name,
      description,
      file_text: fileText,
    })
    .then((r) => r.data);

export const uploadProjectFile = async (
  userId: string,
  projectId: string,
  file: File
): Promise<{ status: string }> => {
  const form = new FormData();
  form.append("file", file);
  form.append("user_id", userId);
  const res = await http.post<{ status: string }>(
    `/projects/${projectId}/upload`,
    form,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return res.data;
};

export const deleteProject = (userId: string, projectId: string) =>
  http
    .delete(`/projects/${projectId}`, { params: { user_id: userId } })
    .then((r) => r.data);
