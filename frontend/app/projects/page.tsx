"use client";

import { useEffect, useRef, useState } from "react";
import {
  FolderOpen,
  Plus,
  Trash2,
  Upload,
  FileText,
  Loader2,
} from "lucide-react";
import toast from "react-hot-toast";
import {
  listProjects,
  createProject,
  deleteProject,
  uploadProjectFile,
  type Project,
} from "@/lib/api";

const USER_ID = "default_user";

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ name: "", description: "" });
  const [creating, setCreating] = useState(false);
  const [uploadingFor, setUploadingFor] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [activeUploadId, setActiveUploadId] = useState<string | null>(null);

  const load = async () => {
    const data = await listProjects(USER_ID).catch(() => []);
    setProjects(data);
    setLoading(false);
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name.trim()) return;
    setCreating(true);
    try {
      const p = await createProject(USER_ID, form.name.trim(), form.description.trim());
      setProjects((prev) => [p, ...prev]);
      setForm({ name: "", description: "" });
      setShowForm(false);
      toast.success("Project created!");
    } catch {
      toast.error("Failed to create project");
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (projectId: string, name: string) => {
    if (!confirm(`Delete project "${name}"?`)) return;
    try {
      await deleteProject(USER_ID, projectId);
      setProjects((prev) => prev.filter((p) => p.project_id !== projectId));
      toast.success("Project deleted");
    } catch {
      toast.error("Failed to delete");
    }
  };

  const triggerUpload = (projectId: string) => {
    setActiveUploadId(projectId);
    fileInputRef.current?.click();
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !activeUploadId) return;
    e.target.value = "";
    setUploadingFor(activeUploadId);
    try {
      await uploadProjectFile(USER_ID, activeUploadId, file);
      toast.success(`"${file.name}" uploaded!`);
    } catch {
      toast.error("Upload failed");
    } finally {
      setUploadingFor(null);
      setActiveUploadId(null);
    }
  };

  return (
    <div className="p-6 max-w-5xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <FolderOpen className="w-6 h-6 text-blue-400" />
            Projects
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Organise knowledge bases — uploaded documents are injected into agent context
          </p>
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className="btn-primary flex items-center gap-2"
        >
          <Plus className="w-4 h-4" />
          New Project
        </button>
      </div>

      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        type="file"
        className="hidden"
        accept=".pdf,.docx,.txt,.csv,.md"
        onChange={handleFileChange}
      />

      {/* Create form */}
      {showForm && (
        <form onSubmit={handleCreate} className="card p-5 mb-6 space-y-3 animate-fade-in">
          <h2 className="font-semibold text-white">Create Project</h2>
          <input
            className="input-field w-full"
            placeholder="Project name *"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            required
          />
          <textarea
            className="input-field w-full"
            rows={2}
            placeholder="Description (optional)"
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
          />
          <div className="flex gap-2">
            <button type="submit" disabled={creating} className="btn-primary flex items-center gap-2">
              {creating && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Create
            </button>
            <button type="button" onClick={() => setShowForm(false)} className="btn-secondary">
              Cancel
            </button>
          </div>
        </form>
      )}

      {/* Project grid */}
      {loading ? (
        <div className="flex justify-center py-20">
          <Loader2 className="w-8 h-8 animate-spin text-blue-500" />
        </div>
      ) : projects.length === 0 ? (
        <div className="text-center py-24 text-slate-500">
          <FolderOpen className="w-12 h-12 mx-auto mb-3 opacity-20" />
          <p className="text-lg font-medium">No projects yet</p>
          <p className="text-sm mt-1">
            Create a project and upload documents to give DBAI context
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {projects.map((p) => (
            <div key={p.project_id} className="card p-5 flex flex-col gap-3 hover:border-slate-600 transition-colors">
              <div className="flex items-start justify-between gap-2">
                <div className="flex-1 min-w-0">
                  <h3 className="font-semibold text-white truncate">{p.name}</h3>
                  {p.description && (
                    <p className="text-xs text-slate-400 mt-0.5 line-clamp-2">{p.description}</p>
                  )}
                </div>
                <button
                  onClick={() => handleDelete(p.project_id, p.name)}
                  className="shrink-0 p-1.5 text-slate-500 hover:text-red-400 hover:bg-slate-700 rounded-lg transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>

              <div className="text-xs text-slate-500">
                ID: <span className="font-mono text-slate-400">{p.project_id.slice(0, 8)}…</span>
              </div>

              {p.file_text && (
                <div className="flex items-center gap-1.5 text-xs text-emerald-400">
                  <FileText className="w-3.5 h-3.5" />
                  Document loaded
                </div>
              )}

              <button
                onClick={() => triggerUpload(p.project_id)}
                disabled={uploadingFor === p.project_id}
                className="btn-secondary flex items-center justify-center gap-2 mt-auto"
              >
                {uploadingFor === p.project_id ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    Uploading…
                  </>
                ) : (
                  <>
                    <Upload className="w-3.5 h-3.5" />
                    Upload Document
                  </>
                )}
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
