"use client";

import { useEffect, useState } from "react";
import {
  GitBranch,
  Play,
  ChevronDown,
  ChevronRight,
  Loader2,
  Clock,
  ArrowRight,
} from "lucide-react";
import toast from "react-hot-toast";
import {
  runCausalChain,
  getCausalChainHistory,
  getCausalChainDetail,
  type CausalChainPayload,
  type CausalChainResult,
} from "@/lib/api";

const USER_ID = "default_user";

function Section({
  title,
  data,
  defaultOpen = false,
}: {
  title: string;
  data: unknown;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  if (!data) return null;

  const renderValue = (v: unknown): React.ReactNode => {
    if (typeof v === "string") return <p className="text-slate-300 text-sm leading-relaxed">{v}</p>;
    if (Array.isArray(v))
      return (
        <ul className="space-y-1">
          {v.map((item, i) => (
            <li key={i} className="flex items-start gap-2 text-sm text-slate-300">
              <ArrowRight className="w-3.5 h-3.5 mt-0.5 text-blue-400 shrink-0" />
              <span>{typeof item === "object" ? JSON.stringify(item, null, 2) : String(item)}</span>
            </li>
          ))}
        </ul>
      );
    if (typeof v === "object" && v !== null)
      return (
        <div className="space-y-2">
          {Object.entries(v as Record<string, unknown>).map(([k, val]) => (
            <div key={k}>
              <p className="text-xs font-medium text-slate-500 uppercase tracking-wide mb-0.5">{k.replace(/_/g, " ")}</p>
              {renderValue(val)}
            </div>
          ))}
        </div>
      );
    return <span className="text-slate-300 text-sm">{String(v)}</span>;
  };

  return (
    <div className="card overflow-hidden">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-5 py-4 hover:bg-slate-700/30 transition-colors"
      >
        <span className="font-semibold text-white">{title}</span>
        {open ? <ChevronDown className="w-4 h-4 text-slate-400" /> : <ChevronRight className="w-4 h-4 text-slate-400" />}
      </button>
      {open && (
        <div className="px-5 pb-5 border-t border-slate-700">{renderValue(data)}</div>
      )}
    </div>
  );
}

export default function CausalChainPage() {
  const [form, setForm] = useState<CausalChainPayload>({
    kpi_name: "",
    data_source: "",
    time_range: "last 30 days",
    dimensions: [],
    user_context: "",
    user_id: USER_ID,
  });
  const [dimensions, setDimensions] = useState("");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<CausalChainResult | null>(null);
  const [history, setHistory] = useState<CausalChainResult[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(true);

  useEffect(() => {
    getCausalChainHistory(USER_ID)
      .then(setHistory)
      .catch(() => {})
      .finally(() => setLoadingHistory(false));
  }, []);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.kpi_name || !form.data_source) return;
    setRunning(true);
    setResult(null);
    try {
      const payload: CausalChainPayload = {
        ...form,
        dimensions: dimensions.split(",").map((d) => d.trim()).filter(Boolean),
      };
      const res = await runCausalChain(payload);
      setResult(res);
      setHistory((prev) => [res, ...prev]);
      toast.success("Analysis complete!");
    } catch (err: unknown) {
      toast.error("Analysis failed. Check your inputs.");
    } finally {
      setRunning(false);
    }
  };

  const loadHistoryItem = async (id: string) => {
    try {
      const detail = await getCausalChainDetail(id);
      setResult(detail);
    } catch {
      toast.error("Failed to load analysis");
    }
  };

  return (
    <div className="flex h-full overflow-hidden">
      {/* Left panel – form + history */}
      <div className="w-80 shrink-0 border-r border-slate-800 flex flex-col overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-800 shrink-0">
          <h1 className="text-lg font-bold text-white flex items-center gap-2">
            <GitBranch className="w-5 h-5 text-blue-400" />
            Causal Chain
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">Multi-factor KPI analysis</p>
        </div>

        {/* Form */}
        <form onSubmit={handleRun} className="p-4 space-y-3 border-b border-slate-800 shrink-0">
          <div>
            <label className="text-xs text-slate-400 mb-1 block">KPI / Metric *</label>
            <input
              className="input-field w-full"
              placeholder="e.g. Monthly Revenue"
              value={form.kpi_name}
              onChange={(e) => setForm({ ...form, kpi_name: e.target.value })}
              required
            />
          </div>
          <div>
            <label className="text-xs text-slate-400 mb-1 block">Data Source *</label>
            <input
              className="input-field w-full"
              placeholder="e.g. sales_db, orders table"
              value={form.data_source}
              onChange={(e) => setForm({ ...form, data_source: e.target.value })}
              required
            />
          </div>
          <div>
            <label className="text-xs text-slate-400 mb-1 block">Time Range</label>
            <select
              className="input-field w-full"
              value={form.time_range}
              onChange={(e) => setForm({ ...form, time_range: e.target.value })}
            >
              {["last 7 days", "last 30 days", "last 90 days", "last 6 months", "last year", "YTD"].map(
                (t) => <option key={t} value={t}>{t}</option>
              )}
            </select>
          </div>
          <div>
            <label className="text-xs text-slate-400 mb-1 block">Dimensions (comma-separated)</label>
            <input
              className="input-field w-full"
              placeholder="region, product, channel"
              value={dimensions}
              onChange={(e) => setDimensions(e.target.value)}
            />
          </div>
          <div>
            <label className="text-xs text-slate-400 mb-1 block">Context (optional)</label>
            <textarea
              className="input-field w-full text-xs"
              rows={2}
              placeholder="Any additional context for the analysis…"
              value={form.user_context}
              onChange={(e) => setForm({ ...form, user_context: e.target.value })}
            />
          </div>
          <button
            type="submit"
            disabled={running}
            className="btn-primary w-full flex items-center justify-center gap-2"
          >
            {running ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Analysing…
              </>
            ) : (
              <>
                <Play className="w-4 h-4" />
                Run Analysis
              </>
            )}
          </button>
        </form>

        {/* History */}
        <div className="flex-1 overflow-y-auto">
          <p className="px-4 py-2 text-xs text-slate-500 font-medium uppercase tracking-wide">
            History
          </p>
          {loadingHistory ? (
            <div className="flex justify-center py-6">
              <Loader2 className="w-4 h-4 animate-spin text-slate-500" />
            </div>
          ) : history.length === 0 ? (
            <p className="px-4 text-xs text-slate-600">No analyses yet</p>
          ) : (
            <div className="space-y-1 px-2">
              {history.map((h) => (
                <button
                  key={h.id}
                  onClick={() => loadHistoryItem(h.id)}
                  className="w-full text-left px-3 py-2.5 rounded-lg hover:bg-slate-800 transition-colors"
                >
                  <p className="text-sm font-medium text-slate-300 truncate">{h.kpi_name}</p>
                  <p className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                    <Clock className="w-3 h-3" />
                    {h.created_at ? new Date(h.created_at).toLocaleDateString() : "—"}
                    <span className="mx-1">·</span>
                    {h.data_source}
                  </p>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Right panel – results */}
      <div className="flex-1 overflow-y-auto p-6">
        {running ? (
          <div className="flex flex-col items-center justify-center h-full gap-4 text-slate-400">
            <Loader2 className="w-10 h-10 animate-spin text-blue-500" />
            <div className="text-center">
              <p className="font-medium text-white">Running 4-step causal analysis…</p>
              <p className="text-sm mt-1">Root causes → Correlations → Time series → Segments</p>
            </div>
          </div>
        ) : result ? (
          <div className="space-y-4 max-w-4xl">
            {/* Summary */}
            <div className="card p-5 border-l-4 border-blue-500">
              <h2 className="font-bold text-lg text-white mb-1">{result.kpi_name}</h2>
              <div className="flex flex-wrap gap-2 mb-3">
                <span className="badge-blue">{result.data_source}</span>
                <span className="badge-gray">{result.time_range}</span>
              </div>
              {result.executive_summary && (
                <p className="text-slate-300 text-sm leading-relaxed">{result.executive_summary}</p>
              )}
            </div>

            <Section title="Root Cause Analysis" data={result.root_causes} defaultOpen />
            <Section title="Multi-Factor Correlations" data={result.correlations} />
            <Section title="Time-Series Comparison" data={result.time_series_analysis} />
            <Section title="Segment Contributions" data={result.segment_contributions} />
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center h-full text-slate-600">
            <GitBranch className="w-14 h-14 mb-4 opacity-20" />
            <p className="text-lg font-medium text-slate-500">No analysis selected</p>
            <p className="text-sm mt-1">Fill in the form and click Run Analysis</p>
          </div>
        )}
      </div>
    </div>
  );
}
