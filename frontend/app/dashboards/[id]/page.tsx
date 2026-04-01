"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  Plus,
  RefreshCw,
  Trash2,
  Loader2,
  BarChart2,
  LineChart,
  PieChart,
  Table,
  Activity,
} from "lucide-react";
import {
  BarChart, Bar, LineChart as RLineChart, Line, PieChart as RPieChart, Pie, Cell,
  AreaChart, Area, ScatterChart, Scatter, XAxis, YAxis, CartesianGrid, Tooltip,
  Legend, ResponsiveContainer,
} from "recharts";
import toast from "react-hot-toast";
import {
  getDashboard, addWidget, refreshWidget, deleteWidget,
  type Dashboard, type Widget, type AddWidgetPayload,
} from "@/lib/api";

const USER_ID = "default_user";
const COLORS = ["#3b82f6", "#8b5cf6", "#10b981", "#f59e0b", "#ef4444", "#06b6d4"];

function ChartRenderer({ widget }: { widget: Widget }) {
  const data = (widget.data as Array<Record<string, unknown>>) || [];

  if (widget.type === "kpi") {
    const value = data[0] ? Object.values(data[0])[0] : "N/A";
    return (
      <div className="flex flex-col items-center justify-center h-full">
        <p className="text-4xl font-bold text-white">{String(value)}</p>
        <p className="text-sm text-slate-400 mt-1">{widget.title}</p>
      </div>
    );
  }

  if (widget.type === "table") {
    const cols = data[0] ? Object.keys(data[0]) : [];
    return (
      <div className="overflow-auto h-full">
        <table className="w-full text-xs text-left">
          <thead>
            <tr className="border-b border-slate-700">
              {cols.map((c) => (
                <th key={c} className="px-2 py-1.5 text-slate-400 font-medium">{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.slice(0, 20).map((row, i) => (
              <tr key={i} className="border-b border-slate-800 hover:bg-slate-700/30">
                {cols.map((c) => (
                  <td key={c} className="px-2 py-1.5 text-slate-300">
                    {String(row[c] ?? "")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  const keys = data[0] ? Object.keys(data[0]).filter((k) => k !== "name" && k !== "label") : [];
  const nameKey = data[0] ? (Object.keys(data[0]).find((k) => k === "name" || k === "label") ?? Object.keys(data[0])[0]) : "name";

  const commonProps = { data, margin: { top: 5, right: 10, left: -10, bottom: 5 } };

  if (widget.type === "bar") {
    return (
      <ResponsiveContainer width="100%" height="100%">
        <BarChart {...commonProps}>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
          <XAxis dataKey={nameKey} tick={{ fill: "#94a3b8", fontSize: 11 }} />
          <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
          <Tooltip contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8 }} />
          {keys.map((k, i) => (
            <Bar key={k} dataKey={k} fill={COLORS[i % COLORS.length]} radius={[2, 2, 0, 0]} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    );
  }

  if (widget.type === "line" || widget.type === "area") {
    const ChartComp = widget.type === "area" ? AreaChart : RLineChart;
    return (
      <ResponsiveContainer width="100%" height="100%">
        <ChartComp {...commonProps}>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
          <XAxis dataKey={nameKey} tick={{ fill: "#94a3b8", fontSize: 11 }} />
          <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
          <Tooltip contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8 }} />
          {keys.map((k, i) =>
            widget.type === "area" ? (
              <Area key={k} type="monotone" dataKey={k} stroke={COLORS[i % COLORS.length]}
                fill={COLORS[i % COLORS.length] + "33"} strokeWidth={2} />
            ) : (
              <Line key={k} type="monotone" dataKey={k} stroke={COLORS[i % COLORS.length]} strokeWidth={2} dot={false} />
            )
          )}
        </ChartComp>
      </ResponsiveContainer>
    );
  }

  if (widget.type === "pie" || widget.type === "donut") {
    return (
      <ResponsiveContainer width="100%" height="100%">
        <RPieChart>
          <Pie
            data={data}
            dataKey={keys[0] || "value"}
            nameKey={nameKey}
            cx="50%"
            cy="50%"
            innerRadius={widget.type === "donut" ? "55%" : 0}
            outerRadius="75%"
            paddingAngle={2}
          >
            {data.map((_, i) => (
              <Cell key={i} fill={COLORS[i % COLORS.length]} />
            ))}
          </Pie>
          <Tooltip contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8 }} />
          <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
        </RPieChart>
      </ResponsiveContainer>
    );
  }

  // Scatter
  if (widget.type === "scatter") {
    return (
      <ResponsiveContainer width="100%" height="100%">
        <ScatterChart {...commonProps}>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
          <XAxis dataKey={keys[0]} tick={{ fill: "#94a3b8", fontSize: 11 }} />
          <YAxis dataKey={keys[1]} tick={{ fill: "#94a3b8", fontSize: 11 }} />
          <Tooltip contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8 }} />
          <Scatter data={data} fill={COLORS[0]} />
        </ScatterChart>
      </ResponsiveContainer>
    );
  }

  return <p className="text-slate-500 text-sm text-center mt-8">No data</p>;
}

function AddWidgetModal({
  onAdd,
  onClose,
}: {
  onAdd: (p: AddWidgetPayload) => Promise<void>;
  onClose: () => void;
}) {
  const [form, setForm] = useState<AddWidgetPayload>({
    title: "",
    type: "bar",
    query: "",
  });
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await onAdd(form);
      onClose();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4">
      <div className="card p-6 w-full max-w-lg space-y-4 animate-slide-up">
        <h2 className="text-lg font-semibold text-white">Add Widget</h2>
        <form onSubmit={submit} className="space-y-3">
          <input
            className="input-field w-full"
            placeholder="Widget title *"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            required
          />
          <select
            className="input-field w-full"
            value={form.type}
            onChange={(e) =>
              setForm({ ...form, type: e.target.value as Widget["type"] })
            }
          >
            {["bar", "line", "area", "pie", "donut", "scatter", "kpi", "table"].map((t) => (
              <option key={t} value={t}>{t.charAt(0).toUpperCase() + t.slice(1)}</option>
            ))}
          </select>
          <textarea
            className="input-field w-full font-mono text-xs"
            placeholder="SQL query *"
            rows={4}
            value={form.query}
            onChange={(e) => setForm({ ...form, query: e.target.value })}
            required
          />
          <input
            className="input-field w-full"
            placeholder="DB connection ID (optional)"
            value={form.db_connection_id || ""}
            onChange={(e) =>
              setForm({ ...form, db_connection_id: e.target.value || undefined })
            }
          />
          <div className="flex gap-2 pt-1">
            <button type="submit" disabled={saving} className="btn-primary flex items-center gap-2">
              {saving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Add Widget
            </button>
            <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default function DashboardDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState<string | null>(null);
  const [showAddWidget, setShowAddWidget] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await getDashboard(id);
      setDashboard(d);
    } catch {
      toast.error("Dashboard not found");
      router.push("/dashboards");
    } finally {
      setLoading(false);
    }
  }, [id, router]);

  useEffect(() => {
    load();
  }, [load]);

  const handleAddWidget = async (payload: AddWidgetPayload) => {
    const widget = await addWidget(id, payload);
    setDashboard((prev) =>
      prev ? { ...prev, widgets: [...prev.widgets, widget] } : prev
    );
    toast.success("Widget added!");
  };

  const handleRefresh = async (widgetId: string) => {
    setRefreshing(widgetId);
    try {
      const updated = await refreshWidget(id, widgetId);
      setDashboard((prev) =>
        prev
          ? {
              ...prev,
              widgets: prev.widgets.map((w) => (w.id === widgetId ? updated : w)),
            }
          : prev
      );
    } catch {
      toast.error("Refresh failed");
    } finally {
      setRefreshing(null);
    }
  };

  const handleDeleteWidget = async (widgetId: string) => {
    if (!confirm("Remove this widget?")) return;
    try {
      await deleteWidget(id, widgetId);
      setDashboard((prev) =>
        prev ? { ...prev, widgets: prev.widgets.filter((w) => w.id !== widgetId) } : prev
      );
    } catch {
      toast.error("Failed to remove widget");
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center items-center h-full">
        <Loader2 className="w-8 h-8 animate-spin text-blue-500" />
      </div>
    );
  }

  if (!dashboard) return null;

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800 bg-slate-900 shrink-0">
        <div className="flex items-center gap-3">
          <button
            onClick={() => router.push("/dashboards")}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
          </button>
          <div>
            <h1 className="text-lg font-bold text-white">{dashboard.name}</h1>
            {dashboard.description && (
              <p className="text-xs text-slate-400">{dashboard.description}</p>
            )}
          </div>
        </div>
        <button
          onClick={() => setShowAddWidget(true)}
          className="btn-primary flex items-center gap-2"
        >
          <Plus className="w-4 h-4" />
          Add Widget
        </button>
      </div>

      {/* Widget grid */}
      <div className="flex-1 overflow-auto p-6">
        {dashboard.widgets.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-slate-500">
            <BarChart2 className="w-12 h-12 mb-3 opacity-30" />
            <p className="font-medium">No widgets yet</p>
            <p className="text-sm mt-1">Add your first widget to start visualising data</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {dashboard.widgets.map((widget) => (
              <div key={widget.id} className="card p-4 flex flex-col gap-3 h-72">
                {/* Widget header */}
                <div className="flex items-center justify-between shrink-0">
                  <h3 className="font-medium text-sm text-white truncate">{widget.title}</h3>
                  <div className="flex items-center gap-1.5">
                    <span className="badge-gray text-xs">{widget.type}</span>
                    <button
                      onClick={() => handleRefresh(widget.id)}
                      disabled={refreshing === widget.id}
                      className="p-1 text-slate-500 hover:text-blue-400 rounded transition-colors"
                    >
                      {refreshing === widget.id ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        <RefreshCw className="w-3.5 h-3.5" />
                      )}
                    </button>
                    <button
                      onClick={() => handleDeleteWidget(widget.id)}
                      className="p-1 text-slate-500 hover:text-red-400 rounded transition-colors"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                {/* Chart area */}
                <div className="flex-1 min-h-0">
                  {widget.data ? (
                    <ChartRenderer widget={widget} />
                  ) : (
                    <div className="flex flex-col items-center justify-center h-full text-slate-600">
                      <Activity className="w-8 h-8 mb-2 opacity-50" />
                      <p className="text-xs">Click refresh to load data</p>
                    </div>
                  )}
                </div>

                {/* AI summary */}
                {widget.ai_summary && (
                  <p className="text-xs text-slate-400 border-t border-slate-700 pt-2 line-clamp-2">
                    {widget.ai_summary}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {showAddWidget && (
        <AddWidgetModal onAdd={handleAddWidget} onClose={() => setShowAddWidget(false)} />
      )}
    </div>
  );
}
