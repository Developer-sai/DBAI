"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  LayoutDashboard,
  Plus,
  Trash2,
  ArrowRight,
  RefreshCw,
  Loader2,
} from "lucide-react";
import toast from "react-hot-toast";
import {
  listDashboards,
  createDashboard,
  deleteDashboard,
  type Dashboard,
} from "@/lib/api";

const USER_ID = "default_user";

export default function DashboardsPage() {
  const [dashboards, setDashboards] = useState<Dashboard[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [showForm, setShowForm] = useState(false);

  const load = async () => {
    try {
      setLoading(true);
      const data = await listDashboards(USER_ID);
      setDashboards(data);
    } catch {
      toast.error("Failed to load dashboards");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setCreating(true);
    try {
      const d = await createDashboard({
        name: newName.trim(),
        description: newDesc.trim(),
        user_id: USER_ID,
      });
      setDashboards((prev) => [d, ...prev]);
      setNewName("");
      setNewDesc("");
      setShowForm(false);
      toast.success("Dashboard created!");
    } catch {
      toast.error("Failed to create dashboard");
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (id: string, name: string) => {
    if (!confirm(`Delete dashboard "${name}"?`)) return;
    try {
      await deleteDashboard(id);
      setDashboards((prev) => prev.filter((d) => d.id !== id));
      toast.success("Deleted");
    } catch {
      toast.error("Failed to delete");
    }
  };

  return (
    <div className="p-6 max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <LayoutDashboard className="w-6 h-6 text-blue-400" />
            AI Dashboards
          </h1>
          <p className="text-slate-400 mt-1 text-sm">
            Drag-and-drop widgets powered by live SQL queries
          </p>
        </div>
        <button onClick={() => setShowForm(!showForm)} className="btn-primary flex items-center gap-2">
          <Plus className="w-4 h-4" />
          New Dashboard
        </button>
      </div>

      {/* Create form */}
      {showForm && (
        <form
          onSubmit={handleCreate}
          className="card p-5 mb-6 space-y-3 animate-fade-in"
        >
          <h2 className="font-semibold text-white">Create Dashboard</h2>
          <input
            className="input-field w-full"
            placeholder="Dashboard name *"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            required
          />
          <input
            className="input-field w-full"
            placeholder="Description (optional)"
            value={newDesc}
            onChange={(e) => setNewDesc(e.target.value)}
          />
          <div className="flex gap-2">
            <button type="submit" disabled={creating} className="btn-primary flex items-center gap-2">
              {creating && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Create
            </button>
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="btn-secondary"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {/* Grid */}
      {loading ? (
        <div className="flex justify-center items-center py-24">
          <Loader2 className="w-8 h-8 animate-spin text-blue-500" />
        </div>
      ) : dashboards.length === 0 ? (
        <div className="text-center py-24 text-slate-500">
          <LayoutDashboard className="w-12 h-12 mx-auto mb-3 opacity-30" />
          <p className="text-lg font-medium">No dashboards yet</p>
          <p className="text-sm mt-1">
            Create your first dashboard to start visualising data
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {dashboards.map((d) => (
            <div
              key={d.id}
              className="card p-5 flex flex-col gap-3 hover:border-slate-600 transition-colors"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex-1 min-w-0">
                  <h3 className="font-semibold text-white truncate">{d.name}</h3>
                  {d.description && (
                    <p className="text-xs text-slate-400 mt-0.5 line-clamp-2">
                      {d.description}
                    </p>
                  )}
                </div>
                <button
                  onClick={() => handleDelete(d.id, d.name)}
                  className="shrink-0 p-1.5 text-slate-500 hover:text-red-400 hover:bg-slate-700 rounded-lg transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>

              <div className="flex items-center gap-2 text-xs text-slate-500">
                <span className="badge-gray">{d.widgets?.length ?? 0} widget{d.widgets?.length !== 1 ? "s" : ""}</span>
                <span>·</span>
                <span>{new Date(d.updated_at).toLocaleDateString()}</span>
              </div>

              <Link
                href={`/dashboards/${d.id}`}
                className="flex items-center gap-1.5 text-sm text-blue-400 hover:text-blue-300 font-medium mt-auto transition-colors"
              >
                Open dashboard
                <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
