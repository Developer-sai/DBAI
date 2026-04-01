"use client";

import { useEffect, useState, useRef } from "react";
import {
  Bell,
  Plus,
  Trash2,
  Play,
  Loader2,
  Clock,
  CheckCircle,
  AlertTriangle,
  Calendar,
} from "lucide-react";
import toast from "react-hot-toast";
import {
  listAlerts,
  createAlert,
  deleteAlert,
  evaluateAlert,
  listSchedules,
  createSchedule,
  deleteSchedule,
  getUnreadAlertEvents,
  markAlertEventsRead,
  type Alert,
  type Schedule,
  type AlertEvent,
} from "@/lib/api";
import { subscribeToAlerts, type SSEAlertEvent } from "@/lib/sse";

const USER_ID = "default_user";
const OPERATORS = ["gt", "lt", "gte", "lte", "eq", "ne"] as const;

type TabKey = "alerts" | "schedules" | "events";

export default function AlertsPage() {
  const [tab, setTab] = useState<TabKey>("alerts");
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [events, setEvents] = useState<AlertEvent[]>([]);
  const [liveEvents, setLiveEvents] = useState<SSEAlertEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAlertForm, setShowAlertForm] = useState(false);
  const [showScheduleForm, setShowScheduleForm] = useState(false);
  const [evaluating, setEvaluating] = useState<string | null>(null);
  const sseRef = useRef<{ close: () => void } | null>(null);

  // ── Form state ─────────────────────────────────────────────
  const [alertForm, setAlertForm] = useState({
    name: "",
    kpi_query: "",
    threshold: 0,
    operator: "gt" as Alert["operator"],
    frequency_minutes: 60,
    db_connection_id: "",
  });

  const [scheduleForm, setScheduleForm] = useState({
    name: "",
    cron_expr: "0 9 * * 1",
    query: "",
    db_connection_id: "",
    dashboard_id: "",
  });

  // ── Load data ────────────────────────────────────────────
  const loadAll = async () => {
    setLoading(true);
    const [a, s, e] = await Promise.all([
      listAlerts(USER_ID).catch(() => []),
      listSchedules(USER_ID).catch(() => []),
      getUnreadAlertEvents(USER_ID).catch(() => []),
    ]);
    setAlerts(a);
    setSchedules(s);
    setEvents(e);
    setLoading(false);
  };

  useEffect(() => {
    loadAll();

    // SSE live alert stream
    sseRef.current = subscribeToAlerts(
      USER_ID,
      (event) => {
        if (event.type === "alert_triggered") {
          setLiveEvents((prev) => [event, ...prev].slice(0, 20));
          toast.error(
            `🔔 Alert: ${event.alert_name ?? "Unknown"} — value ${event.value}`,
            { duration: 6000 }
          );
        }
      }
    );

    return () => {
      sseRef.current?.close();
    };
  }, []);

  // ── Create alert ─────────────────────────────────────────
  const handleCreateAlert = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const a = await createAlert({
        ...alertForm,
        user_id: USER_ID,
        is_active: true,
        db_connection_id: alertForm.db_connection_id || undefined,
      });
      setAlerts((prev) => [a, ...prev]);
      setAlertForm({ name: "", kpi_query: "", threshold: 0, operator: "gt", frequency_minutes: 60, db_connection_id: "" });
      setShowAlertForm(false);
      toast.success("Alert created!");
    } catch {
      toast.error("Failed to create alert");
    }
  };

  // ── Delete alert ─────────────────────────────────────────
  const handleDeleteAlert = async (id: string) => {
    if (!confirm("Delete this alert?")) return;
    await deleteAlert(id).catch(() => toast.error("Failed"));
    setAlerts((prev) => prev.filter((a) => a.id !== id));
    toast.success("Deleted");
  };

  // ── Evaluate alert ────────────────────────────────────────
  const handleEvaluate = async (id: string) => {
    setEvaluating(id);
    try {
      const res = await evaluateAlert(id);
      if (res.triggered) {
        toast.error(`Alert triggered! Value: ${res.value}`);
      } else {
        toast.success(`No trigger. Value: ${res.value ?? "N/A"}`);
      }
    } catch {
      toast.error("Evaluation error");
    } finally {
      setEvaluating(null);
    }
  };

  // ── Create schedule ───────────────────────────────────────
  const handleCreateSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const s = await createSchedule({
        ...scheduleForm,
        user_id: USER_ID,
        is_active: true,
        db_connection_id: scheduleForm.db_connection_id || undefined,
        dashboard_id: scheduleForm.dashboard_id || undefined,
      });
      setSchedules((prev) => [s, ...prev]);
      setShowScheduleForm(false);
      toast.success("Schedule created!");
    } catch {
      toast.error("Failed to create schedule");
    }
  };

  // ── Mark events read ──────────────────────────────────────
  const markRead = async () => {
    const ids = events.map((e) => e.id);
    if (!ids.length) return;
    await markAlertEventsRead(ids).catch(() => {});
    setEvents([]);
    toast.success("Marked as read");
  };

  const tabs: { key: TabKey; label: string; count?: number }[] = [
    { key: "alerts", label: "Alerts", count: alerts.length },
    { key: "schedules", label: "Schedules", count: schedules.length },
    { key: "events", label: "Events", count: events.length + liveEvents.length },
  ];

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800 shrink-0">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <Bell className="w-5 h-5 text-blue-400" />
            Alerts & Schedules
          </h1>
          <p className="text-sm text-slate-400 mt-0.5">
            Real-time KPI monitoring and automated reports
          </p>
        </div>
        <button
          onClick={() => tab === "alerts" ? setShowAlertForm(true) : setShowScheduleForm(true)}
          className="btn-primary flex items-center gap-2"
        >
          <Plus className="w-4 h-4" />
          {tab === "alerts" ? "New Alert" : tab === "schedules" ? "New Schedule" : ""}
        </button>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 px-6 pt-3 border-b border-slate-800 shrink-0">
        {tabs.map(({ key, label, count }) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`px-4 py-2 text-sm font-medium rounded-t-lg border-b-2 transition-colors ${
              tab === key
                ? "border-blue-500 text-blue-400"
                : "border-transparent text-slate-500 hover:text-slate-300"
            }`}
          >
            {label}
            {count !== undefined && (
              <span className="ml-2 text-xs bg-slate-700 px-1.5 py-0.5 rounded-full">{count}</span>
            )}
          </button>
        ))}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-6">
        {loading ? (
          <div className="flex justify-center py-16">
            <Loader2 className="w-6 h-6 animate-spin text-blue-500" />
          </div>
        ) : (
          <>
            {/* ── ALERTS tab ──────────────────────────────────── */}
            {tab === "alerts" && (
              <div className="space-y-4 max-w-4xl">
                {showAlertForm && (
                  <form onSubmit={handleCreateAlert} className="card p-5 space-y-3 animate-fade-in">
                    <h3 className="font-semibold text-white">New Alert</h3>
                    <input className="input-field w-full" placeholder="Alert name *" value={alertForm.name}
                      onChange={(e) => setAlertForm({ ...alertForm, name: e.target.value })} required />
                    <textarea className="input-field w-full font-mono text-xs" rows={3}
                      placeholder="SQL query returning a single numeric value *"
                      value={alertForm.kpi_query}
                      onChange={(e) => setAlertForm({ ...alertForm, kpi_query: e.target.value })} required />
                    <div className="grid grid-cols-3 gap-3">
                      <div>
                        <label className="text-xs text-slate-400">Operator</label>
                        <select className="input-field w-full mt-1" value={alertForm.operator}
                          onChange={(e) => setAlertForm({ ...alertForm, operator: e.target.value as Alert["operator"] })}>
                          {OPERATORS.map((o) => <option key={o} value={o}>{o}</option>)}
                        </select>
                      </div>
                      <div>
                        <label className="text-xs text-slate-400">Threshold</label>
                        <input className="input-field w-full mt-1" type="number"
                          value={alertForm.threshold}
                          onChange={(e) => setAlertForm({ ...alertForm, threshold: Number(e.target.value) })} />
                      </div>
                      <div>
                        <label className="text-xs text-slate-400">Check every (min)</label>
                        <input className="input-field w-full mt-1" type="number" min="1"
                          value={alertForm.frequency_minutes}
                          onChange={(e) => setAlertForm({ ...alertForm, frequency_minutes: Number(e.target.value) })} />
                      </div>
                    </div>
                    <input className="input-field w-full" placeholder="DB connection ID (optional)"
                      value={alertForm.db_connection_id}
                      onChange={(e) => setAlertForm({ ...alertForm, db_connection_id: e.target.value })} />
                    <div className="flex gap-2">
                      <button type="submit" className="btn-primary">Create Alert</button>
                      <button type="button" onClick={() => setShowAlertForm(false)} className="btn-secondary">Cancel</button>
                    </div>
                  </form>
                )}

                {alerts.length === 0 ? (
                  <div className="text-center py-16 text-slate-500">
                    <Bell className="w-10 h-10 mx-auto mb-2 opacity-20" />
                    <p>No alerts configured</p>
                  </div>
                ) : (
                  alerts.map((alert) => (
                    <div key={alert.id} className="card p-4 flex items-center gap-4">
                      <div className={`w-2 h-12 rounded-full shrink-0 ${alert.is_active ? "bg-emerald-500" : "bg-slate-600"}`} />
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-white">{alert.name}</p>
                        <p className="text-xs text-slate-400 font-mono truncate mt-0.5">{alert.kpi_query}</p>
                        <div className="flex items-center gap-2 mt-1.5">
                          <span className="badge-gray">{alert.operator} {alert.threshold}</span>
                          <span className="badge-gray">every {alert.frequency_minutes}m</span>
                          {alert.is_active ? <span className="badge-green">active</span> : <span className="badge-gray">paused</span>}
                        </div>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <button onClick={() => handleEvaluate(alert.id)} disabled={evaluating === alert.id}
                          className="p-2 text-slate-400 hover:text-blue-400 hover:bg-slate-700 rounded-lg transition-colors">
                          {evaluating === alert.id ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                        </button>
                        <button onClick={() => handleDeleteAlert(alert.id)}
                          className="p-2 text-slate-400 hover:text-red-400 hover:bg-slate-700 rounded-lg transition-colors">
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {/* ── SCHEDULES tab ────────────────────────────────── */}
            {tab === "schedules" && (
              <div className="space-y-4 max-w-4xl">
                {showScheduleForm && (
                  <form onSubmit={handleCreateSchedule} className="card p-5 space-y-3 animate-fade-in">
                    <h3 className="font-semibold text-white">New Schedule</h3>
                    <input className="input-field w-full" placeholder="Schedule name *" value={scheduleForm.name}
                      onChange={(e) => setScheduleForm({ ...scheduleForm, name: e.target.value })} required />
                    <div>
                      <label className="text-xs text-slate-400 mb-1 block">Cron expression (5-part)</label>
                      <input className="input-field w-full font-mono" placeholder="0 9 * * 1 (Mon 9am)"
                        value={scheduleForm.cron_expr}
                        onChange={(e) => setScheduleForm({ ...scheduleForm, cron_expr: e.target.value })} />
                    </div>
                    <textarea className="input-field w-full font-mono text-xs" rows={3}
                      placeholder="SQL query to run on schedule"
                      value={scheduleForm.query}
                      onChange={(e) => setScheduleForm({ ...scheduleForm, query: e.target.value })} />
                    <input className="input-field w-full" placeholder="Dashboard ID (optional)"
                      value={scheduleForm.dashboard_id}
                      onChange={(e) => setScheduleForm({ ...scheduleForm, dashboard_id: e.target.value })} />
                    <div className="flex gap-2">
                      <button type="submit" className="btn-primary">Create Schedule</button>
                      <button type="button" onClick={() => setShowScheduleForm(false)} className="btn-secondary">Cancel</button>
                    </div>
                  </form>
                )}

                {schedules.length === 0 ? (
                  <div className="text-center py-16 text-slate-500">
                    <Calendar className="w-10 h-10 mx-auto mb-2 opacity-20" />
                    <p>No schedules configured</p>
                  </div>
                ) : (
                  schedules.map((s) => (
                    <div key={s.id} className="card p-4 flex items-center gap-4">
                      <Calendar className="w-8 h-8 text-blue-400 shrink-0" />
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-white">{s.name}</p>
                        <p className="text-xs font-mono text-slate-400 mt-0.5">{s.cron_expr}</p>
                        {s.query && (
                          <p className="text-xs text-slate-500 truncate mt-0.5">{s.query}</p>
                        )}
                      </div>
                      <button onClick={() => { if (confirm("Delete schedule?")) { deleteSchedule(s.id).then(() => setSchedules((p) => p.filter((x) => x.id !== s.id))); }}}
                        className="p-2 text-slate-400 hover:text-red-400 hover:bg-slate-700 rounded-lg transition-colors shrink-0">
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  ))
                )}
              </div>
            )}

            {/* ── EVENTS tab ───────────────────────────────────── */}
            {tab === "events" && (
              <div className="space-y-3 max-w-4xl">
                {(events.length > 0 || liveEvents.length > 0) && (
                  <div className="flex justify-between items-center">
                    <p className="text-sm text-slate-400">
                      {events.length} stored · {liveEvents.length} live
                    </p>
                    {events.length > 0 && (
                      <button onClick={markRead} className="btn-secondary text-xs py-1.5">
                        Mark all read
                      </button>
                    )}
                  </div>
                )}

                {liveEvents.map((ev, i) => (
                  <div key={i} className="card p-4 border-l-4 border-red-500 animate-fade-in flex items-center gap-3">
                    <AlertTriangle className="w-5 h-5 text-red-400 shrink-0" />
                    <div className="flex-1">
                      <p className="font-medium text-white">{ev.alert_name}</p>
                      <p className="text-xs text-slate-400 mt-0.5">
                        Value: <span className="text-red-300">{ev.value}</span> {ev.operator} {ev.threshold}
                      </p>
                    </div>
                    <span className="text-xs text-slate-500">live</span>
                  </div>
                ))}

                {events.map((ev) => (
                  <div key={ev.id} className="card p-4 flex items-center gap-3">
                    <AlertTriangle className="w-5 h-5 text-yellow-400 shrink-0" />
                    <div className="flex-1">
                      <p className="font-medium text-white">{ev.alert_name}</p>
                      <p className="text-xs text-slate-400 mt-0.5">
                        Value: {ev.value} {ev.operator} {ev.threshold}
                      </p>
                    </div>
                    <span className="text-xs text-slate-500">
                      {new Date(ev.created_at).toLocaleString()}
                    </span>
                  </div>
                ))}

                {events.length === 0 && liveEvents.length === 0 && (
                  <div className="text-center py-16 text-slate-500">
                    <CheckCircle className="w-10 h-10 mx-auto mb-2 opacity-20" />
                    <p>No alert events — all clear!</p>
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
