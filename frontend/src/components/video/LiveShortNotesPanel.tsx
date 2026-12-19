"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Bookmark,
  Camera,
  ChevronDown,
  Clock,
  Download,
  Edit3,
  FileText,
  KeyRound,
  Lightbulb,
  MonitorPlay,
  Play,
  Plus,
  RefreshCw,
  Search,
  Sigma,
  Sparkles,
  Square,
  Star,
  Table2,
  Trash2,
  X,
  Zap,
} from "lucide-react";
import { api, MEDIA_BASE } from "@/lib/api";
import {
  computeFrameDiff,
  grabPlayerFrame,
  isScreenCaptureSupported,
  runBrowserOcr,
  ScreenCaptureSession,
  startPlayerScreenCapture,
} from "@/lib/screenCapture";
import {
  LectureFrameCaptureResult,
  LectureNote,
  LectureNotesCollection,
  NoteCategory,
  VideoLecture,
} from "@/lib/types";
import { cn, formatDurationHMS } from "@/lib/utils";
import { MathText } from "@/components/math/MathText";
import { Button, Card, Input } from "@/components/ui/primitives";

const CATEGORY_META: Record<
  NoteCategory,
  {
    label: string;
    shortLabel: string;
    icon: React.ComponentType<{ className?: string }>;
    cardClass: string;
    pillClass: string;
    highlightClass: string;
    chipClass: string;
  }
> = {
  formula: {
    label: "Formula / Eq",
    shortLabel: "Formulas",
    icon: Sigma,
    cardClass:
      "border-l-4 border-l-indigo-500 border-indigo-200/80 bg-gradient-to-br from-indigo-50/95 via-white to-violet-50/60",
    pillClass: "bg-indigo-600 text-white",
    highlightClass: "bg-indigo-100/75 border-indigo-200 text-indigo-950",
    chipClass: "border-indigo-200 bg-indigo-50 text-indigo-700 hover:bg-indigo-100",
  },
  trick: {
    label: "Short Trick",
    shortLabel: "Tricks",
    icon: Zap,
    cardClass:
      "border-l-4 border-l-amber-500 border-amber-200/80 bg-gradient-to-br from-amber-50/95 via-white to-orange-50/60",
    pillClass: "bg-amber-500 text-white",
    highlightClass: "bg-amber-100/80 border-amber-300/80 text-amber-950",
    chipClass: "border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100",
  },
  remember: {
    label: "Must Remember",
    shortLabel: "Remember",
    icon: Lightbulb,
    cardClass:
      "border-l-4 border-l-emerald-500 border-emerald-200/80 bg-gradient-to-br from-emerald-50/95 via-white to-teal-50/60",
    pillClass: "bg-emerald-600 text-white",
    highlightClass: "bg-emerald-100/75 border-emerald-200 text-emerald-950",
    chipClass: "border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100",
  },
  trap: {
    label: "Exam Trap",
    shortLabel: "Traps",
    icon: AlertTriangle,
    cardClass:
      "border-l-4 border-l-rose-500 border-rose-200/80 bg-gradient-to-br from-rose-50/95 via-white to-pink-50/60",
    pillClass: "bg-rose-600 text-white",
    highlightClass: "bg-rose-100/75 border-rose-200 text-rose-950",
    chipClass: "border-rose-200 bg-rose-50 text-rose-800 hover:bg-rose-100",
  },
  comparison: {
    label: "Cheat Rule",
    shortLabel: "Cheat Rules",
    icon: Table2,
    cardClass:
      "border-l-4 border-l-cyan-500 border-cyan-200/80 bg-gradient-to-br from-cyan-50/95 via-white to-sky-50/60",
    pillClass: "bg-cyan-600 text-white",
    highlightClass: "bg-cyan-100/75 border-cyan-200 text-cyan-950",
    chipClass: "border-cyan-200 bg-cyan-50 text-cyan-800 hover:bg-cyan-100",
  },
};

const VISION_KEY_STORAGE = "gate_arena_vision_api_key";

export function LiveShortNotesPanel({
  lecture,
  currentTimeSeconds,
  isPlaying,
  onSeekTo,
  refreshSignal = 0,
  playerElement = null,
}: {
  lecture: VideoLecture;
  currentTimeSeconds: number;
  isPlaying: boolean;
  onSeekTo: (seconds: number) => void;
  refreshSignal?: number;
  playerElement?: HTMLDivElement | null;
}) {
  const [collection, setCollection] = useState<LectureNotesCollection | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [showPdfMenu, setShowPdfMenu] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [timelineMode, setTimelineMode] = useState<"dynamic" | "all">("dynamic");
  const [autoFollow, setAutoFollow] = useState(true);
  const [categoryFilter, setCategoryFilter] = useState<NoteCategory | "all" | "starred">("all");
  const [searchQuery, setSearchQuery] = useState("");

  // Live On-Screen Capture state
  const [screenWatching, setScreenWatching] = useState(false);
  const [capturingFrame, setCapturingFrame] = useState(false);
  const [liveStatusMsg, setLiveStatusMsg] = useState<string | null>(null);
  const [showVisionKeyBox, setShowVisionKeyBox] = useState(false);
  const [visionApiKey, setVisionApiKey] = useState<string>(() => {
    if (typeof window === "undefined") return "";
    return localStorage.getItem(VISION_KEY_STORAGE) || "";
  });
  const [previewImageUrl, setPreviewImageUrl] = useState<string | null>(null);

  const screenSessionRef = useRef<ScreenCaptureSession | null>(null);
  const lastFrameSigRef = useRef<Uint8Array | null>(null);
  const lastCaptureEpochRef = useRef<number>(0);
  const captureBusyRef = useRef<boolean>(false);
  const currentTimeRef = useRef<number>(currentTimeSeconds);
  const playerElementRef = useRef<HTMLDivElement | null>(playerElement);
  const visionKeyRef = useRef<string>(visionApiKey);

  useEffect(() => {
    currentTimeRef.current = currentTimeSeconds;
  }, [currentTimeSeconds]);

  useEffect(() => {
    playerElementRef.current = playerElement;
  }, [playerElement]);

  useEffect(() => {
    visionKeyRef.current = visionApiKey;
  }, [visionApiKey]);

  // Quick-capture / edit form state
  const [showComposer, setShowComposer] = useState(false);
  const [editingNoteId, setEditingNoteId] = useState<string | null>(null);
  const [formCategory, setFormCategory] = useState<NoteCategory>("trick");
  const [formTopic, setFormTopic] = useState("");
  const [formTitle, setFormTitle] = useState("");
  const [formFormula, setFormFormula] = useState("");
  const [formContent, setFormContent] = useState("");
  const [formTimestamp, setFormTimestamp] = useState(0);
  const [savingNote, setSavingNote] = useState(false);

  const scrollBoxRef = useRef<HTMLDivElement | null>(null);
  const activeCardRef = useRef<HTMLDivElement | null>(null);
  const pdfMenuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .get<LectureNotesCollection>(`/lectures/${lecture.id}/notes`)
      .then((data) => {
        if (!cancelled) {
          setCollection(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load dynamic short notes");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [lecture.id, refreshSignal]);

  const stopScreenWatch = useCallback(() => {
    if (screenSessionRef.current) {
      screenSessionRef.current.stop();
      screenSessionRef.current = null;
    }
    lastFrameSigRef.current = null;
    setScreenWatching(false);
    setLiveStatusMsg(null);
  }, []);

  useEffect(() => {
    return () => {
      if (screenSessionRef.current) {
        screenSessionRef.current.stop();
        screenSessionRef.current = null;
      }
    };
  }, []);

  const processCapturedFrame = useCallback(
    async (forceCapture: boolean) => {
      const session = screenSessionRef.current;
      if (!session || captureBusyRef.current) return;

      const grabbed = grabPlayerFrame(session, playerElementRef.current);
      if (!grabbed) return;

      const nowMs = Date.now();
      const diff = computeFrameDiff(lastFrameSigRef.current, grabbed.signature);
      const elapsedSec = (nowMs - lastCaptureEpochRef.current) / 1000;

      if (!forceCapture) {
        const slideChanged = lastFrameSigRef.current === null || (diff >= 0.055 && elapsedSec >= 12);
        const periodicRefresh = elapsedSec >= 40 && diff >= 0.015;
        if (!slideChanged && !periodicRefresh) {
          return;
        }
      }

      captureBusyRef.current = true;
      setCapturingFrame(true);
      const tsSec = Math.max(0, Math.floor(currentTimeRef.current));

      try {
        const trimmedKey = visionKeyRef.current.trim();
        let ocrText = "";
        if (!trimmedKey) {
          setLiveStatusMsg(`Reading slide on screen @ ${formatDurationHMS(tsSec)}...`);
          ocrText = await runBrowserOcr(grabbed.dataUrl);
        } else {
          setLiveStatusMsg(`Analyzing screen with AI Vision @ ${formatDurationHMS(tsSec)}...`);
        }

        const res = await api.post<LectureFrameCaptureResult>(
          `/lectures/${lecture.id}/notes/from-frame`,
          {
            timestamp_seconds: tsSec,
            image_data_url: grabbed.dataUrl,
            ocr_text: ocrText || undefined,
            vision_api_key: trimmedKey || undefined,
            vision_provider: "auto",
            force_capture: forceCapture,
          }
        );

        lastFrameSigRef.current = grabbed.signature;
        lastCaptureEpochRef.current = Date.now();

        if (res.created && res.note) {
          const createdNote = res.note;
          setCollection((prev) => {
            if (!prev) return prev;
            const nextNotes = [...prev.notes, createdNote].sort(
              (a, b) => a.timestamp_seconds - b.timestamp_seconds
            );
            return {
              ...prev,
              total_notes: nextNotes.length,
              notes: nextNotes,
            };
          });
          setLiveStatusMsg(`Captured on-screen note @ ${formatDurationHMS(createdNote.timestamp_seconds)}`);
        } else {
          setLiveStatusMsg(res.reason);
        }
      } catch (err) {
        setLiveStatusMsg(err instanceof Error ? err.message : "Failed to analyze screen frame");
      } finally {
        captureBusyRef.current = false;
        setCapturingFrame(false);
      }
    },
    [lecture.id]
  );

  const handleToggleScreenWatch = async () => {
    if (screenWatching) {
      stopScreenWatch();
      return;
    }
    if (!isScreenCaptureSupported()) {
      setError("Live screen capture is not supported in this browser. Try Chrome or Edge.");
      return;
    }
    setError(null);
    try {
      const session = await startPlayerScreenCapture(playerElementRef.current);
      session.track.addEventListener("ended", () => {
        stopScreenWatch();
      });
      screenSessionRef.current = session;
      lastFrameSigRef.current = null;
      lastCaptureEpochRef.current = 0;
      setScreenWatching(true);
      setLiveStatusMsg("Watching video player screen for slides & formulas...");
      void processCapturedFrame(true);
    } catch (err) {
      if (err instanceof Error && err.name === "NotAllowedError") {
        setLiveStatusMsg("Screen share cancelled.");
      } else {
        setError(err instanceof Error ? err.message : "Unable to start screen watch");
      }
    }
  };

  // Auto-watch screen frames while video is playing
  useEffect(() => {
    if (!screenWatching || !isPlaying) return;
    const timer = setInterval(() => {
      void processCapturedFrame(false);
    }, 3500);
    return () => clearInterval(timer);
  }, [screenWatching, isPlaying, processCapturedFrame]);

  const handleSaveVisionKey = (val: string) => {
    setVisionApiKey(val);
    if (typeof window !== "undefined") {
      if (val.trim()) {
        localStorage.setItem(VISION_KEY_STORAGE, val.trim());
      } else {
        localStorage.removeItem(VISION_KEY_STORAGE);
      }
    }
  };

  // Close PDF dropdown on outside click
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (pdfMenuRef.current && !pdfMenuRef.current.contains(e.target as Node)) {
        setShowPdfMenu(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const effectiveWatchSeconds = Math.max(
    currentTimeSeconds,
    lecture.last_position_seconds || 0,
    lecture.watched_seconds || 0
  );

  // Determine unlocked notes (Dynamic Live reveals notes up to current watch position + first intro note)
  const { unlockedNotes, nextLockedNote, activeNoteId } = useMemo(() => {
    const all = collection?.notes || [];
    if (all.length === 0) {
      return { unlockedNotes: [] as LectureNote[], nextLockedNote: null as LectureNote | null, activeNoteId: null as string | null };
    }

    const unlocked =
      timelineMode === "all" || lecture.status === "completed"
        ? all
        : all.filter(
            (n, idx) =>
              idx === 0 ||
              n.source_type === "user_custom" ||
              n.source_type === "auto_screen" ||
              n.timestamp_seconds <= effectiveWatchSeconds
          );

    const locked =
      timelineMode === "all" || lecture.status === "completed"
        ? []
        : all.filter(
            (n, idx) =>
              idx > 0 &&
              n.source_type !== "user_custom" &&
              n.source_type !== "auto_screen" &&
              n.timestamp_seconds > effectiveWatchSeconds
          );

    // Find the note matching current playback timestamp
    let activeId: string | null = null;
    for (let i = all.length - 1; i >= 0; i--) {
      if (all[i].timestamp_seconds <= currentTimeSeconds + 5) {
        activeId = all[i].id;
        break;
      }
    }
    if (!activeId && unlocked.length > 0) {
      activeId = unlocked[0].id;
    }

    return {
      unlockedNotes: unlocked,
      nextLockedNote: locked[0] || null,
      activeNoteId: activeId,
    };
  }, [collection?.notes, timelineMode, lecture.status, effectiveWatchSeconds, currentTimeSeconds]);

  // Smooth container-only auto-scroll to active note while watching (without jerking the outer page)
  useEffect(() => {
    if (!autoFollow || !activeNoteId || !activeCardRef.current || !scrollBoxRef.current) return;
    const container = scrollBoxRef.current;
    const card = activeCardRef.current;
    const cardTop = card.offsetTop - container.offsetTop;
    const cardBottom = cardTop + card.offsetHeight;
    const viewTop = container.scrollTop;
    const viewBottom = viewTop + container.clientHeight;
    if (cardTop < viewTop || cardBottom > viewBottom) {
      container.scrollTo({
        top: Math.max(0, cardTop - 16),
        behavior: "smooth",
      });
    }
  }, [activeNoteId, autoFollow]);

  const filteredNotes = useMemo(() => {
    return unlockedNotes.filter((n) => {
      if (categoryFilter === "starred" && !n.is_starred) return false;
      if (categoryFilter !== "all" && categoryFilter !== "starred" && n.category !== categoryFilter) {
        return false;
      }
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const hay = `${n.topic_name} ${n.title} ${n.highlight_formula || ""} ${n.content}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [unlockedNotes, categoryFilter, searchQuery]);

  const handleRegenerate = async () => {
    setSyncing(true);
    setError(null);
    try {
      const data = await api.post<LectureNotesCollection>(`/lectures/${lecture.id}/notes/generate`, {
        force_regenerate: true,
        current_position_seconds: Math.floor(currentTimeSeconds),
      });
      setCollection(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to regenerate notes");
    } finally {
      setSyncing(false);
    }
  };

  const handleDownloadPdf = async (scope: "all" | "watched", starredOnly = false) => {
    setShowPdfMenu(false);
    setDownloadingPdf(true);
    setError(null);
    try {
      const params = new URLSearchParams({ scope });
      if (scope === "watched") {
        params.set("max_seconds", String(Math.floor(effectiveWatchSeconds)));
      }
      if (categoryFilter !== "all" && categoryFilter !== "starred") {
        params.set("category", categoryFilter);
      }
      if (starredOnly || categoryFilter === "starred") {
        params.set("starred_only", "true");
      }
      const safeTitle = `${lecture.subject_code}_${lecture.title}`.replace(/[^a-z0-9_-]+/gi, "_");
      await api.downloadFile(
        `/lectures/${lecture.id}/notes/pdf?${params.toString()}`,
        `GATE_Short_Notes_${safeTitle}.pdf`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to download PDF");
    } finally {
      setDownloadingPdf(false);
    }
  };

  const openQuickCapture = () => {
    setEditingNoteId(null);
    setFormCategory("trick");
    setFormTopic(lecture.title);
    setFormTitle("");
    setFormFormula("");
    setFormContent("");
    setFormTimestamp(Math.floor(currentTimeSeconds));
    setShowComposer(true);
  };

  const openEditNote = (note: LectureNote) => {
    setEditingNoteId(note.id);
    setFormCategory(note.category);
    setFormTopic(note.topic_name);
    setFormTitle(note.title);
    setFormFormula(note.highlight_formula || "");
    setFormContent(note.content);
    setFormTimestamp(note.timestamp_seconds);
    setShowComposer(true);
  };

  const handleSaveNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formTitle.trim() || !formContent.trim()) return;
    setSavingNote(true);
    setError(null);
    try {
      if (editingNoteId) {
        const updated = await api.patch<LectureNote>(`/lectures/${lecture.id}/notes/${editingNoteId}`, {
          category: formCategory,
          topic_name: formTopic.trim() || "Quick Capture",
          title: formTitle.trim(),
          highlight_formula: formFormula.trim() || null,
          content: formContent.trim(),
          timestamp_seconds: formTimestamp,
        });
        setCollection((prev) =>
          prev
            ? {
                ...prev,
                notes: prev.notes.map((n) => (n.id === updated.id ? updated : n)),
              }
            : prev
        );
      } else {
        const created = await api.post<LectureNote>(`/lectures/${lecture.id}/notes`, {
          category: formCategory,
          topic_name: formTopic.trim() || "Quick Capture",
          title: formTitle.trim(),
          highlight_formula: formFormula.trim() || undefined,
          content: formContent.trim(),
          timestamp_seconds: formTimestamp,
          is_starred: true,
        });
        setCollection((prev) => {
          if (!prev) return prev;
          const nextNotes = [...prev.notes, created].sort(
            (a, b) => a.timestamp_seconds - b.timestamp_seconds
          );
          return {
            ...prev,
            total_notes: nextNotes.length,
            notes: nextNotes,
          };
        });
      }
      setShowComposer(false);
      setEditingNoteId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save short note");
    } finally {
      setSavingNote(false);
    }
  };

  const handleToggleStar = async (note: LectureNote) => {
    try {
      const updated = await api.patch<LectureNote>(`/lectures/${lecture.id}/notes/${note.id}`, {
        is_starred: !note.is_starred,
      });
      setCollection((prev) =>
        prev
          ? { ...prev, notes: prev.notes.map((n) => (n.id === updated.id ? updated : n)) }
          : prev
      );
    } catch {
      // ignore
    }
  };

  const handleDeleteNote = async (noteId: string) => {
    try {
      await api.delete(`/lectures/${lectureIdSafe(lecture.id)}/notes/${noteId}`);
      setCollection((prev) =>
        prev
          ? {
              ...prev,
              total_notes: Math.max(0, prev.total_notes - 1),
              notes: prev.notes.filter((n) => n.id !== noteId),
            }
          : prev
      );
    } catch {
      // ignore
    }
  };

  return (
    <Card className="overflow-hidden border-indigo-200/80 shadow-sm flex flex-col bg-white">
      {/* Vibrant Dynamic Header */}
      <div className="bg-gradient-to-r from-indigo-700 via-violet-700 to-fuchsia-600 px-4 py-3.5 text-white">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <div className="h-8 w-8 rounded-lg bg-white/15 backdrop-blur-xs flex items-center justify-center shrink-0">
              <Sparkles className="w-4 h-4 text-amber-300" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold tracking-tight truncate">
                  Live Short Notes Maker
                </h3>
                <span
                  className={cn(
                    "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider",
                    isPlaying
                      ? "bg-emerald-400/25 text-emerald-100 border border-emerald-300/40"
                      : "bg-white/15 text-indigo-100"
                  )}
                >
                  <span
                    className={cn(
                      "w-1.5 h-1.5 rounded-full",
                      isPlaying ? "bg-emerald-300 animate-pulse" : "bg-indigo-200"
                    )}
                  />
                  {isPlaying ? "Syncing Live" : "Synced"} • {formatDurationHMS(currentTimeSeconds)}
                </span>
              </div>
              <p className="text-[11px] text-indigo-100/90 truncate">
                {collection
                  ? `${unlockedNotes.length}/${collection.total_notes} high-yield cards visible • Formulas, tricks & traps`
                  : "Auto-generating timestamped formulas & short tricks..."}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-1.5 flex-wrap">
            <button
              type="button"
              onClick={() => void handleToggleScreenWatch()}
              title="Watch the running video screen and auto-build short notes from slides & board"
              className={cn(
                "inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-[11px] font-semibold transition-colors cursor-pointer",
                screenWatching
                  ? "bg-emerald-400 text-slate-950 hover:bg-emerald-300"
                  : "bg-white/20 hover:bg-white/30 text-white border border-white/25"
              )}
            >
              {screenWatching ? (
                <>
                  <Square className="w-3 h-3 fill-current" />
                  Watching
                </>
              ) : (
                <>
                  <MonitorPlay className="w-3.5 h-3.5" />
                  Watch Screen Live
                </>
              )}
            </button>

            {screenWatching && (
              <button
                type="button"
                onClick={() => void processCapturedFrame(true)}
                disabled={capturingFrame}
                title="Capture and analyze current slide on screen right now"
                className="inline-flex items-center gap-1 rounded-lg bg-white text-indigo-900 hover:bg-indigo-50 px-2.5 py-1.5 text-[11px] font-semibold transition-colors cursor-pointer disabled:opacity-60"
              >
                <Camera className="w-3.5 h-3.5" />
                {capturingFrame ? "Reading..." : "Capture Slide"}
              </button>
            )}

            <button
              type="button"
              onClick={handleRegenerate}
              disabled={syncing || loading}
              title="Re-sync notes with YouTube chapters / transcript"
              className="inline-flex items-center gap-1 rounded-lg bg-white/15 hover:bg-white/25 px-2.5 py-1.5 text-[11px] font-medium text-white transition-colors cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={cn("w-3.5 h-3.5", syncing && "animate-spin")} />
              Sync
            </button>

            {/* Colorful PDF Download Dropdown */}
            <div className="relative" ref={pdfMenuRef}>
              <div className="inline-flex rounded-lg overflow-hidden shadow-xs">
                <button
                  type="button"
                  onClick={() => void handleDownloadPdf("all")}
                  disabled={downloadingPdf || loading}
                  className="inline-flex items-center gap-1.5 bg-amber-400 hover:bg-amber-300 text-slate-950 font-semibold px-3 py-1.5 text-xs transition-colors cursor-pointer disabled:opacity-60"
                >
                  <Download className="w-3.5 h-3.5" />
                  {downloadingPdf ? "Exporting..." : "PDF"}
                </button>
                <button
                  type="button"
                  onClick={() => setShowPdfMenu((v) => !v)}
                  disabled={downloadingPdf || loading}
                  aria-label="PDF export options"
                  className="bg-amber-500 hover:bg-amber-400 text-slate-950 px-1.5 py-1.5 border-l border-amber-600/30 transition-colors cursor-pointer"
                >
                  <ChevronDown className="w-3.5 h-3.5" />
                </button>
              </div>

              {showPdfMenu && (
                <div className="absolute right-0 mt-1.5 w-60 rounded-xl border border-slate-200 bg-white text-slate-800 shadow-lg py-1.5 z-30 text-xs">
                  <button
                    type="button"
                    onClick={() => void handleDownloadPdf("all")}
                    className="w-full text-left px-3 py-2 hover:bg-indigo-50 flex items-center gap-2 cursor-pointer"
                  >
                    <FileText className="w-3.5 h-3.5 text-indigo-600" />
                    <div>
                      <div className="font-semibold text-slate-900">Complete Lecture PDF</div>
                      <div className="text-[10px] text-slate-500">All formulas, tricks & traps</div>
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDownloadPdf("watched")}
                    className="w-full text-left px-3 py-2 hover:bg-emerald-50 flex items-center gap-2 cursor-pointer"
                  >
                    <Clock className="w-3.5 h-3.5 text-emerald-600" />
                    <div>
                      <div className="font-semibold text-slate-900">Watched So Far PDF</div>
                      <div className="text-[10px] text-slate-500">
                        Captured up to {formatDurationHMS(effectiveWatchSeconds)}
                      </div>
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDownloadPdf("all", true)}
                    className="w-full text-left px-3 py-2 hover:bg-amber-50 flex items-center gap-2 cursor-pointer"
                  >
                    <Star className="w-3.5 h-3.5 text-amber-500 fill-amber-400" />
                    <div>
                      <div className="font-semibold text-slate-900">Pinned Notes Only PDF</div>
                      <div className="text-[10px] text-slate-500">Only your ★ starred cards</div>
                    </div>
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Controls & Colorful Filter Strip */}
      <div className="p-3 border-b border-slate-200 bg-slate-50/80 space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 text-[11px]">
            <button
              type="button"
              onClick={() => setTimelineMode("dynamic")}
              className={cn(
                "px-2.5 py-1 rounded-md font-medium transition-colors cursor-pointer",
                timelineMode === "dynamic"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 hover:text-slate-900"
              )}
            >
              Dynamic (As You Watch)
            </button>
            <button
              type="button"
              onClick={() => setTimelineMode("all")}
              className={cn(
                "px-2.5 py-1 rounded-md font-medium transition-colors cursor-pointer",
                timelineMode === "all"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 hover:text-slate-900"
              )}
            >
              Full Lecture ({collection?.total_notes || 0})
            </button>
          </div>

          <div className="flex items-center gap-2">
            <label className="inline-flex items-center gap-1.5 text-[11px] text-slate-600 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={autoFollow}
                onChange={(e) => setAutoFollow(e.target.checked)}
                className="rounded border-slate-300 accent-indigo-600"
              />
              Auto-follow
            </label>
            <Button size="sm" variant="outline" onClick={openQuickCapture} className="h-7 px-2.5 text-[11px]">
              <Plus className="w-3.5 h-3.5 text-indigo-600" />
              Add @ {formatDurationHMS(currentTimeSeconds)}
            </Button>
          </div>
        </div>

        {/* Category Pills + Search */}
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setCategoryFilter("all")}
            className={cn(
              "px-2 py-0.5 rounded-md border text-[11px] font-medium transition-colors cursor-pointer",
              categoryFilter === "all"
                ? "bg-slate-900 text-white border-slate-900"
                : "bg-white text-slate-600 border-slate-200 hover:bg-slate-100"
            )}
          >
            All ({unlockedNotes.length})
          </button>
          {(Object.keys(CATEGORY_META) as NoteCategory[]).map((cat) => {
            const meta = CATEGORY_META[cat];
            const Icon = meta.icon;
            const count = unlockedNotes.filter((n) => n.category === cat).length;
            const active = categoryFilter === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setCategoryFilter(active ? "all" : cat)}
                className={cn(
                  "inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[11px] font-medium transition-colors cursor-pointer",
                  active ? meta.pillClass + " border-transparent" : meta.chipClass
                )}
              >
                <Icon className="w-3 h-3" />
                {meta.shortLabel} ({count})
              </button>
            );
          })}
          <button
            type="button"
            onClick={() => setCategoryFilter(categoryFilter === "starred" ? "all" : "starred")}
            className={cn(
              "inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[11px] font-medium transition-colors cursor-pointer",
              categoryFilter === "starred"
                ? "bg-amber-500 text-white border-amber-500"
                : "bg-white text-amber-700 border-amber-200 hover:bg-amber-50"
            )}
          >
            <Bookmark className="w-3 h-3" />
            Pinned
          </button>
        </div>

        <div className="flex items-center gap-2">
          <div className="relative flex-1">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter formulas, short tricks, keywords..."
              className="w-full h-8 pl-8 pr-3 rounded-lg border border-slate-200 bg-white text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-400"
            />
          </div>
          <button
            type="button"
            onClick={() => setShowVisionKeyBox((v) => !v)}
            title="Optional Gemini / OpenAI API key for handwritten board & LaTeX Vision OCR"
            className={cn(
              "inline-flex items-center gap-1 h-8 px-2.5 rounded-lg border text-[11px] font-medium shrink-0 cursor-pointer transition-colors",
              visionApiKey.trim()
                ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                : "border-slate-200 bg-white text-slate-600 hover:bg-slate-100"
            )}
          >
            <KeyRound className="w-3.5 h-3.5" />
            {visionApiKey.trim() ? "AI Vision Ready" : "AI Vision"}
          </button>
        </div>

        {/* Live Screen Watch Status Bar */}
        {(screenWatching || liveStatusMsg) && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50/90 px-2.5 py-1.5 flex items-center justify-between gap-2 text-[11px] text-emerald-900">
            <div className="flex items-center gap-1.5 min-w-0">
              <span
                className={cn(
                  "w-2 h-2 rounded-full shrink-0",
                  capturingFrame
                    ? "bg-amber-500 animate-ping"
                    : screenWatching
                    ? "bg-emerald-500 animate-pulse"
                    : "bg-slate-400"
                )}
              />
              <span className="truncate font-medium">
                {liveStatusMsg || "Live screen watch active"}
              </span>
            </div>
            {screenWatching && !isPlaying && (
              <span className="text-[10px] text-emerald-700 shrink-0">
                Play video for auto-capture
              </span>
            )}
          </div>
        )}

        {/* Optional Vision AI Key Config */}
        {showVisionKeyBox && (
          <div className="rounded-lg border border-indigo-200 bg-indigo-50/80 p-2.5 space-y-1.5 text-[11px]">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-indigo-950">
                Optional AI Vision Key (Gemini or OpenAI)
              </span>
              <button
                type="button"
                onClick={() => setShowVisionKeyBox(false)}
                className="text-slate-500 hover:text-slate-800 cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
            <p className="text-[10px] text-slate-600">
              Without a key, browser OCR reads slide text + saves slide snapshots. Add a Gemini or OpenAI key (saved only in your browser) to also read handwritten boards &amp; complex math formulas.
            </p>
            <input
              type="password"
              value={visionApiKey}
              onChange={(e) => handleSaveVisionKey(e.target.value)}
              placeholder="Paste AIza... (Gemini) or sk-... (OpenAI)"
              className="w-full h-7 px-2.5 rounded-md border border-indigo-200 bg-white text-xs font-mono text-slate-800"
            />
          </div>
        )}
      </div>

      {/* Quick Capture / Edit Composer */}
      {showComposer && (
        <form
          onSubmit={handleSaveNote}
          className="p-3.5 border-b border-indigo-200 bg-indigo-50/70 space-y-2.5"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-indigo-900">
              {editingNoteId ? "Edit Short Note" : `Quick Capture @ ${formatDurationHMS(formTimestamp)}`}
            </span>
            <button
              type="button"
              onClick={() => setShowComposer(false)}
              className="text-[11px] text-slate-500 hover:text-slate-800 cursor-pointer"
            >
              Cancel
            </button>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <select
              value={formCategory}
              onChange={(e) => setFormCategory(e.target.value as NoteCategory)}
              className="h-8 rounded-lg border border-slate-300 bg-white px-2 text-xs text-slate-800"
            >
              <option value="formula">Formula / Equation</option>
              <option value="trick">Short Trick / Shortcut</option>
              <option value="remember">Must Remember</option>
              <option value="trap">Common Exam Trap</option>
              <option value="comparison">Cheat Rule / Comparison</option>
            </select>
            <Input
              placeholder="Topic (e.g. B+ Trees)"
              value={formTopic}
              onChange={(e) => setFormTopic(e.target.value)}
              className="h-8 text-xs"
            />
          </div>
          <Input
            placeholder="Short title (e.g. 2PL Deadlock Rule)"
            value={formTitle}
            onChange={(e) => setFormTitle(e.target.value)}
            required
            className="h-8 text-xs"
          />
          <Input
            placeholder="Key formula or 1-line shortcut (optional, supports $LaTeX$)"
            value={formFormula}
            onChange={(e) => setFormFormula(e.target.value)}
            className="h-8 text-xs font-mono"
          />
          <textarea
            rows={3}
            placeholder="Crisp bullets to remember (use **bold** and $math$)..."
            value={formContent}
            onChange={(e) => setFormContent(e.target.value)}
            required
            className="w-full rounded-lg border border-slate-300 bg-white p-2 text-xs text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          />
          <div className="flex justify-end gap-2">
            <Button type="submit" size="sm" disabled={savingNote} className="h-7 text-xs">
              {savingNote ? "Saving..." : editingNoteId ? "Update Note" : "Save Note"}
            </Button>
          </div>
        </form>
      )}

      {error && (
        <div className="m-3 p-2.5 rounded-lg border border-rose-200 bg-rose-50 text-xs text-rose-700">
          {error}
        </div>
      )}

      {/* Scrollable Colorful Notes Stream */}
      <div
        ref={scrollBoxRef}
        className="p-3.5 space-y-3 max-h-[680px] overflow-y-auto bg-slate-50/40"
      >
        {loading ? (
          <div className="space-y-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-28 rounded-xl bg-slate-200/70 animate-pulse" />
            ))}
          </div>
        ) : filteredNotes.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center space-y-2">
            <p className="text-xs font-medium text-slate-700">
              No short notes match this filter yet.
            </p>
            <p className="text-[11px] text-slate-500">
              Switch to &quot;Full Lecture&quot; to preview upcoming topics or click &quot;Add @ {formatDurationHMS(currentTimeSeconds)}&quot; to capture a note.
            </p>
          </div>
        ) : (
          filteredNotes.map((note) => {
            const meta = CATEGORY_META[note.category] || CATEGORY_META.remember;
            const Icon = meta.icon;
            const isActive = note.id === activeNoteId;

            return (
              <div
                key={note.id}
                ref={isActive ? activeCardRef : undefined}
                className={cn(
                  "rounded-xl border p-3.5 transition-all duration-300 shadow-2xs",
                  meta.cardClass,
                  isActive && "ring-2 ring-indigo-500/70 shadow-md"
                )}
              >
                {/* Card Top Meta Row */}
                <div className="flex flex-wrap items-center justify-between gap-1.5 mb-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span
                      className={cn(
                        "inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider",
                        meta.pillClass
                      )}
                    >
                      <Icon className="w-3 h-3" />
                      {meta.label}
                    </span>

                    <button
                      type="button"
                      onClick={() => onSeekTo(note.timestamp_seconds)}
                      title="Jump video to this timestamp"
                      className="inline-flex items-center gap-1 rounded-md bg-slate-900/10 hover:bg-indigo-600 hover:text-white px-2 py-0.5 text-[10px] font-mono font-semibold text-slate-700 transition-colors cursor-pointer"
                    >
                      <Play className="w-2.5 h-2.5 fill-current" />
                      {formatDurationHMS(note.timestamp_seconds)}
                    </button>

                    {isActive && (
                      <span className="inline-flex items-center gap-1 rounded-md bg-indigo-600/15 text-indigo-800 px-1.5 py-0.5 text-[10px] font-bold">
                        NOW IN VIDEO
                      </span>
                    )}

                    {note.source_type === "user_custom" && (
                      <span className="inline-flex items-center rounded-md bg-fuchsia-100 text-fuchsia-800 px-1.5 py-0.5 text-[10px] font-semibold">
                        MY NOTE
                      </span>
                    )}

                    {note.source_type === "auto_screen" && (
                      <span className="inline-flex items-center gap-1 rounded-md bg-emerald-100 text-emerald-800 px-1.5 py-0.5 text-[10px] font-semibold">
                        <Camera className="w-2.5 h-2.5" />
                        ON SCREEN
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => void handleToggleStar(note)}
                      title={note.is_starred ? "Unpin note" : "Pin important note"}
                      className="p-1 rounded-md hover:bg-white/80 text-slate-400 hover:text-amber-500 cursor-pointer"
                    >
                      <Star
                        className={cn(
                          "w-3.5 h-3.5",
                          note.is_starred && "text-amber-500 fill-amber-400"
                        )}
                      />
                    </button>
                    <button
                      type="button"
                      onClick={() => openEditNote(note)}
                      title="Edit note"
                      className="p-1 rounded-md hover:bg-white/80 text-slate-400 hover:text-indigo-600 cursor-pointer"
                    >
                      <Edit3 className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDeleteNote(note.id)}
                      title="Delete note"
                      className="p-1 rounded-md hover:bg-white/80 text-slate-400 hover:text-rose-600 cursor-pointer"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                {/* Topic & Title */}
                <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-0.5">
                  {note.topic_name}
                </div>
                <h4 className="text-sm font-bold text-slate-900 mb-2 leading-snug">
                  {note.title}
                </h4>

                {/* Highlighted Formula / Trick Callout Box */}
                {note.highlight_formula && (
                  <div
                    className={cn(
                      "rounded-lg border px-2.5 py-2 mb-2 text-xs font-medium",
                      meta.highlightClass
                    )}
                  >
                    <MathText text={note.highlight_formula} />
                  </div>
                )}

                {/* Concise Bullet Points */}
                <div className="text-xs text-slate-700 leading-relaxed">
                  <MathText text={note.content} />
                </div>

                {/* Captured On-Screen Slide / Board Snapshot */}
                {note.image_url && (
                  <button
                    type="button"
                    onClick={() =>
                      setPreviewImageUrl(
                        note.image_url!.startsWith("http")
                          ? note.image_url!
                          : `${MEDIA_BASE}${note.image_url}`
                      )
                    }
                    className="mt-2.5 block w-full overflow-hidden rounded-lg border border-slate-200 bg-slate-900/5 hover:border-indigo-400 transition-colors cursor-pointer"
                  >
                    <img
                      src={
                        note.image_url.startsWith("http")
                          ? note.image_url
                          : `${MEDIA_BASE}${note.image_url}`
                      }
                      alt={`Captured slide at ${formatDurationHMS(note.timestamp_seconds)}`}
                      className="w-full max-h-40 object-contain bg-slate-950/90"
                    />
                  </button>
                )}
              </div>
            );
          })
        )}

        {/* Dynamic Upcoming Preview in Live Mode */}
        {timelineMode === "dynamic" && nextLockedNote && (
          <div className="rounded-xl border border-dashed border-indigo-300 bg-indigo-50/50 p-3 flex items-center justify-between gap-3">
            <div className="min-w-0">
              <div className="text-[11px] font-semibold text-indigo-800 flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5 shrink-0" />
                Next note auto-captures at {formatDurationHMS(nextLockedNote.timestamp_seconds)}
              </div>
              <div className="text-[11px] text-slate-600 truncate mt-0.5">
                {nextLockedNote.topic_name}: {nextLockedNote.title}
              </div>
            </div>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => setTimelineMode("all")}
              className="h-7 text-[11px] shrink-0"
            >
              Show All
            </Button>
          </div>
        )}
      </div>

      {/* Full-Size Captured Slide Preview Modal */}
      {previewImageUrl && (
        <div
          className="fixed inset-0 z-50 bg-slate-950/80 flex items-center justify-center p-4"
          onClick={() => setPreviewImageUrl(null)}
        >
          <div
            className="relative max-w-4xl w-full bg-white rounded-xl overflow-hidden shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              onClick={() => setPreviewImageUrl(null)}
              className="absolute top-2.5 right-2.5 rounded-full bg-slate-900/80 text-white p-1.5 hover:bg-slate-900 cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
            <img
              src={previewImageUrl}
              alt="Captured lecture slide"
              className="w-full max-h-[82vh] object-contain bg-slate-950"
            />
          </div>
        </div>
      )}
    </Card>
  );
}

function lectureIdSafe(id: number): number {
  return id;
}
