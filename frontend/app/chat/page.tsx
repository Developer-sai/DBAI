"use client";

import { useEffect, useRef, useState } from "react";
import { CopilotChat } from "@copilotkit/react-ui";
import { Mic, MicOff, Upload, FolderOpen, X, Loader2 } from "lucide-react";
import toast from "react-hot-toast";
import { transcribeAudio, listProjects, type Project } from "@/lib/api";

const USER_ID = "default_user"; // In production replace with auth session user id

export default function ChatPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProject, setSelectedProject] = useState<string>("");
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [transcribedText, setTranscribedText] = useState("");
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  // Load projects
  useEffect(() => {
    listProjects(USER_ID)
      .then(setProjects)
      .catch(() => {});
  }, []);

  // ── Voice recording ────────────────────────────────────────
  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream, { mimeType: "audio/webm" });
      audioChunksRef.current = [];

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(audioChunksRef.current, { type: "audio/webm" });
        setIsTranscribing(true);
        try {
          const result = await transcribeAudio(blob);
          setTranscribedText(result.text);
          toast.success("Voice transcribed! Edit and press Enter to send.");
        } catch {
          toast.error("Transcription failed. Please try again.");
        } finally {
          setIsTranscribing(false);
        }
      };

      mediaRecorderRef.current = recorder;
      recorder.start();
      setIsRecording(true);
    } catch {
      toast.error("Microphone access denied.");
    }
  };

  const stopRecording = () => {
    mediaRecorderRef.current?.stop();
    setIsRecording(false);
  };

  const toggleRecording = () =>
    isRecording ? stopRecording() : startRecording();

  return (
    <div className="flex flex-col h-full">
      {/* ── Top bar ─────────────────────────────────────────── */}
      <header className="flex items-center justify-between px-6 py-4 border-b border-slate-800 bg-slate-900 shrink-0">
        <div>
          <h1 className="text-xl font-bold text-white">Ask DBAI</h1>
          <p className="text-sm text-slate-400 mt-0.5">
            Natural language queries on any connected database
          </p>
        </div>

        <div className="flex items-center gap-3">
          {/* Project selector */}
          <div className="flex items-center gap-2">
            <FolderOpen className="w-4 h-4 text-slate-400" />
            <select
              value={selectedProject}
              onChange={(e) => setSelectedProject(e.target.value)}
              className="input-field py-1.5 text-xs min-w-[140px]"
            >
              <option value="">No project</option>
              {projects.map((p) => (
                <option key={p.project_id} value={p.project_id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>

          {/* Voice button */}
          <button
            onClick={toggleRecording}
            disabled={isTranscribing}
            title={isRecording ? "Stop recording" : "Voice input (Whisper)"}
            className={`p-2 rounded-lg transition-all ${
              isRecording
                ? "bg-red-600 text-white animate-pulse2"
                : isTranscribing
                ? "bg-slate-700 text-slate-400 cursor-wait"
                : "bg-slate-700 text-slate-300 hover:bg-slate-600"
            }`}
          >
            {isTranscribing ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : isRecording ? (
              <MicOff className="w-4 h-4" />
            ) : (
              <Mic className="w-4 h-4" />
            )}
          </button>
        </div>
      </header>

      {/* Transcription preview */}
      {transcribedText && (
        <div className="mx-6 mt-3 p-3 bg-blue-900/20 border border-blue-700/40 rounded-lg flex items-start gap-2 shrink-0">
          <Mic className="w-4 h-4 text-blue-400 mt-0.5 shrink-0" />
          <p className="text-sm text-blue-300 flex-1">{transcribedText}</p>
          <button
            onClick={() => setTranscribedText("")}
            className="text-slate-500 hover:text-slate-300 shrink-0"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* ── CopilotKit chat ──────────────────────────────────── */}
      <div className="flex-1 overflow-hidden relative">
        <CopilotChat
          className="h-full copilotKitChat"
          labels={{
            title: "DBAI",
            initial: selectedProject
              ? `👋 Ask me anything about your database. Project "${selectedProject}" is loaded.`
              : "👋 Ask me anything about your database.\n\nTry: *Show me total sales by region this month* or *Which products are selling best?*",
            placeholder: "Ask about your data, write SQL, or explore trends…",
          }}
          instructions={
            selectedProject
              ? `Use project_id: ${selectedProject} for context. User ID: ${USER_ID}.`
              : `User ID: ${USER_ID}.`
          }
        />
      </div>
    </div>
  );
}
