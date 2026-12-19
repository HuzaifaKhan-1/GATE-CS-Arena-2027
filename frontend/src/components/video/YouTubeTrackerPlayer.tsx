"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  Clock,
  ExternalLink,
  Link2,
  Play,
  RotateCcw,
  SlidersHorizontal,
  Unlock,
  Lock,
} from "lucide-react";
import { api } from "@/lib/api";
import { VideoLecture } from "@/lib/types";
import { formatDurationHMS } from "@/lib/utils";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, ProgressBar } from "@/components/ui/primitives";

declare global {
  interface Window {
    YT?: {
      Player: new (
        element: HTMLElement | string,
        options: {
          videoId: string;
          playerVars?: Record<string, string | number>;
          events?: {
            onReady?: (event: { target: YTPlayerInstance }) => void;
            onStateChange?: (event: { data: number; target: YTPlayerInstance }) => void;
          };
        }
      ) => YTPlayerInstance;
      PlayerState?: {
        PLAYING: number;
        PAUSED: number;
        ENDED: number;
      };
    };
    onYouTubeIframeAPIReady?: () => void;
  }
}

interface YTPlayerInstance {
  getCurrentTime: () => number;
  getDuration: () => number;
  seekTo: (seconds: number, allowSeekAhead: boolean) => void;
  destroy: () => void;
}

export function YouTubeTrackerPlayer({
  lecture,
  onUpdated,
  onStartTest,
  onTimeUpdate,
  seekToRequest,
  onUrlSaved,
  onPlayerContainerReady,
}: {
  lecture: VideoLecture;
  onUpdated: (updated: VideoLecture) => void;
  onStartTest: (testId: string) => void;
  onTimeUpdate?: (seconds: number, isPlaying: boolean) => void;
  seekToRequest?: { seconds: number; nonce: number } | null;
  onUrlSaved?: () => void;
  onPlayerContainerReady?: (el: HTMLDivElement | null) => void;
}) {
  const playerWrapperRef = useRef<HTMLDivElement | null>(null);
  const playerHostRef = useRef<HTMLDivElement | null>(null);
  const playerRef = useRef<YTPlayerInstance | null>(null);
  const isPlayingRef = useRef(false);
  const pendingDeltaRef = useRef(0);
  const lastPositionRef = useRef(lecture.last_position_seconds || 0);
  const onTimeUpdateRef = useRef(onTimeUpdate);

  useEffect(() => {
    onPlayerContainerReady?.(playerWrapperRef.current);
    return () => {
      onPlayerContainerReady?.(null);
    };
  }, [onPlayerContainerReady, lecture.id, lecture.youtube_video_id]);

  useEffect(() => {
    onTimeUpdateRef.current = onTimeUpdate;
  }, [onTimeUpdate]);

  const [draftManualPct, setDraftManualPct] = useState<number | null>(null);
  const manualPct = draftManualPct ?? Math.round(lecture.watched_percentage);
  const [urlInput, setUrlInput] = useState(lecture.youtube_url || "");
  const [instructorInput, setInstructorInput] = useState(lecture.instructor || "");
  const [durationHoursInput, setDurationHoursInput] = useState(
    lecture.duration_seconds > 0 ? (lecture.duration_seconds / 3600).toFixed(2) : ""
  );
  const [showUrlEditor, setShowUrlEditor] = useState(!lecture.youtube_video_id);
  const [showResetConfirm, setShowResetConfirm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Handle seek requests from Live Short Notes timestamp pills
  useEffect(() => {
    if (!seekToRequest) return;
    const sec = Math.max(0, Math.floor(seekToRequest.seconds));
    lastPositionRef.current = sec;
    onTimeUpdateRef.current?.(sec, isPlayingRef.current);
    if (playerRef.current) {
      try {
        playerRef.current.seekTo(sec, true);
      } catch {
        // ignore if player not ready yet
      }
    }
  }, [seekToRequest]);

  // Flush tracked watch delta to FastAPI
  const flushProgress = async () => {
    const delta = pendingDeltaRef.current;
    const pos = Math.floor(lastPositionRef.current);
    if (delta <= 0) return;
    pendingDeltaRef.current = 0;
    try {
      const updated = await api.patch<VideoLecture>(`/lectures/${lecture.id}/progress`, {
        delta_seconds: delta,
        last_position_seconds: pos,
      });
      onUpdated(updated);
    } catch {
      // restore delta on failure
      pendingDeltaRef.current += delta;
    }
  };

  useEffect(() => {
    if (!lecture.youtube_video_id) return;

    let cancelled = false;
    let tickInterval: ReturnType<typeof setInterval> | null = null;
    let syncInterval: ReturnType<typeof setInterval> | null = null;

    const initPlayer = () => {
      if (cancelled || !playerHostRef.current || !window.YT?.Player) return;
      if (playerRef.current) {
        try {
          playerRef.current.destroy();
        } catch {
          // ignore
        }
        playerRef.current = null;
      }

      const mountEl = document.createElement("div");
      playerHostRef.current.innerHTML = "";
      playerHostRef.current.appendChild(mountEl);

      playerRef.current = new window.YT.Player(mountEl, {
        videoId: lecture.youtube_video_id!,
        playerVars: {
          start: Math.floor(lecture.last_position_seconds || 0),
          rel: 0,
          modestbranding: 1,
        },
        events: {
          onStateChange: (event) => {
            const playingState = window.YT?.PlayerState?.PLAYING ?? 1;
            const endedState = window.YT?.PlayerState?.ENDED ?? 0;
            if (event.data === playingState) {
              isPlayingRef.current = true;
              try {
                lastPositionRef.current = event.target.getCurrentTime() || lastPositionRef.current;
              } catch {
                // ignore
              }
              onTimeUpdateRef.current?.(Math.floor(lastPositionRef.current), true);
            } else {
              isPlayingRef.current = false;
              try {
                lastPositionRef.current = event.target.getCurrentTime() || lastPositionRef.current;
              } catch {
                // ignore
              }
              onTimeUpdateRef.current?.(Math.floor(lastPositionRef.current), false);
              void flushProgress();
              if (event.data === endedState) {
                void api
                  .patch<VideoLecture>(`/lectures/${lecture.id}/progress`, {
                    mark_completed: true,
                  })
                  .then(onUpdated)
                  .catch(() => {});
              }
            }
          },
        },
      });
    };

    if (window.YT?.Player) {
      initPlayer();
    } else {
      const existingScript = document.querySelector('script[src="https://www.youtube.com/iframe_api"]');
      if (!existingScript) {
        const tag = document.createElement("script");
        tag.src = "https://www.youtube.com/iframe_api";
        document.body.appendChild(tag);
      }
      const prevReady = window.onYouTubeIframeAPIReady;
      window.onYouTubeIframeAPIReady = () => {
        if (prevReady) prevReady();
        initPlayer();
      };
    }

    // Track real playback seconds while playing
    tickInterval = setInterval(() => {
      if (isPlayingRef.current && playerRef.current) {
        pendingDeltaRef.current += 1;
        try {
          lastPositionRef.current = playerRef.current.getCurrentTime();
        } catch {
          // ignore
        }
        onTimeUpdateRef.current?.(Math.floor(lastPositionRef.current), true);
      }
    }, 1000);

    // Auto-save every 10 seconds
    syncInterval = setInterval(() => {
      if (pendingDeltaRef.current >= 5) {
        void flushProgress();
      }
    }, 10000);

    return () => {
      cancelled = true;
      isPlayingRef.current = false;
      if (tickInterval) clearInterval(tickInterval);
      if (syncInterval) clearInterval(syncInterval);
      void flushProgress();
      if (playerRef.current) {
        try {
          playerRef.current.destroy();
        } catch {
          // ignore
        }
        playerRef.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lecture.id, lecture.youtube_video_id]);

  const handleSaveUrl = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const durSec = durationHoursInput ? Math.round(parseFloat(durationHoursInput) * 3600) : undefined;
      const updated = await api.patch<VideoLecture>(`/lectures/${lecture.id}/url`, {
        youtube_url: urlInput,
        instructor: instructorInput || undefined,
        duration_seconds: durSec && !Number.isNaN(durSec) ? durSec : undefined,
      });
      onUpdated(updated);
      setShowUrlEditor(false);
      onUrlSaved?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save YouTube URL");
    } finally {
      setSaving(false);
    }
  };

  const handleManualProgressSave = async () => {
    setSaving(true);
    setError(null);
    try {
      const updated = await api.patch<VideoLecture>(`/lectures/${lecture.id}/progress`, {
        manual_percentage: manualPct,
      });
      setDraftManualPct(null);
      onUpdated(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update progress");
    } finally {
      setSaving(false);
    }
  };

  const handleToggleCompleted = async () => {
    setSaving(true);
    setError(null);
    try {
      const updated = await api.patch<VideoLecture>(`/lectures/${lecture.id}/progress`, {
        mark_completed: lecture.status !== "completed",
      });
      onUpdated(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update completion status");
    } finally {
      setSaving(false);
    }
  };

  const handleReset = async () => {
    setSaving(true);
    try {
      const updated = await api.post<VideoLecture>(`/lectures/${lecture.id}/reset`);
      setDraftManualPct(null);
      lastPositionRef.current = 0;
      onTimeUpdateRef.current?.(0, false);
      onUpdated(updated);
      setShowResetConfirm(false);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card className="overflow-hidden border-slate-200">
      <CardHeader className="border-b border-slate-200 bg-slate-50/70">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-1">
              <Badge variant="indigo">{lecture.subject_code}</Badge>
              <Badge
                variant={
                  lecture.status === "completed"
                    ? "emerald"
                    : lecture.status === "in_progress"
                    ? "amber"
                    : "default"
                }
              >
                {lecture.status === "completed"
                  ? "Completed"
                  : lecture.status === "in_progress"
                  ? "In Progress"
                  : "Not Started"}
              </Badge>
              {lecture.url_verified && <Badge variant="cyan">Verified Video</Badge>}
            </div>
            <CardTitle className="text-lg">{lecture.title}</CardTitle>
            <p className="text-xs text-slate-500 mt-0.5">
              {lecture.subject_name} • {lecture.instructor || "Instructor not specified"}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setShowUrlEditor((v) => !v)}
            >
              <Link2 className="w-3.5 h-3.5" />
              {lecture.youtube_video_id ? "Edit URL" : "Add YouTube URL"}
            </Button>
            {lecture.youtube_url && (
              <a
                href={lecture.youtube_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 h-8 px-3 text-xs rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              >
                <ExternalLink className="w-3.5 h-3.5" />
                YouTube
              </a>
            )}
          </div>
        </div>
      </CardHeader>

      <CardContent className="p-0">
        {error && (
          <div className="m-4 p-3 rounded-lg border border-rose-200 bg-rose-50 text-xs text-rose-700">
            {error}
          </div>
        )}

        {showUrlEditor && (
          <form onSubmit={handleSaveUrl} className="p-5 border-b border-slate-200 bg-slate-50 space-y-3">
            <div className="text-xs font-medium text-slate-700">
              Supply your exact YouTube lecture URL (supports watch?v=..., youtu.be/..., or 11-char ID)
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <Input
                placeholder="https://www.youtube.com/watch?v=..."
                value={urlInput}
                onChange={(e) => setUrlInput(e.target.value)}
                required
                className="md:col-span-2"
              />
              <Input
                placeholder="Duration in hours (e.g. 8.5)"
                type="number"
                step="0.1"
                value={durationHoursInput}
                onChange={(e) => setDurationHoursInput(e.target.value)}
              />
            </div>
            <div className="flex items-center justify-between gap-3">
              <Input
                placeholder="Instructor / Channel name"
                value={instructorInput}
                onChange={(e) => setInstructorInput(e.target.value)}
                className="max-w-xs"
              />
              <div className="flex gap-2">
                {lecture.youtube_video_id && (
                  <Button type="button" variant="ghost" size="sm" onClick={() => setShowUrlEditor(false)}>
                    Cancel
                  </Button>
                )}
                <Button type="submit" size="sm" disabled={saving}>
                  Save Video Link
                </Button>
              </div>
            </div>
          </form>
        )}

        {/* Video Embed Area */}
        {lecture.youtube_video_id ? (
          <div ref={playerWrapperRef} className="relative aspect-video w-full bg-slate-950">
            <div ref={playerHostRef} className="w-full h-full [&>iframe]:w-full [&>iframe]:h-full" />
          </div>
        ) : (
          <div className="aspect-video w-full bg-slate-100 flex flex-col items-center justify-center p-6 text-center border-b border-slate-200">
            <Play className="w-10 h-10 text-slate-400 mb-3" />
            <p className="text-sm font-medium text-slate-800">No YouTube URL added for {lecture.title}</p>
            <p className="text-xs text-slate-500 mt-1 max-w-md">
              Paste your preferred YouTube lecture URL above to embed the player and automatically track playback progress.
            </p>
          </div>
        )}

        {/* Live Progress & Controls */}
        <div className="p-5 space-y-5">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <div className="flex items-center gap-4 text-slate-600">
                <span>
                  Watched: <strong className="font-mono text-slate-900">{formatDurationHMS(lecture.watched_seconds)}</strong>
                </span>
                <span>
                  Total: <strong className="font-mono text-slate-900">{lecture.duration_seconds > 0 ? formatDurationHMS(lecture.duration_seconds) : "Not set"}</strong>
                </span>
                {lecture.last_watched_at && (
                  <span className="flex items-center gap-1 text-slate-500">
                    <Clock className="w-3.5 h-3.5" />
                    Last watched {new Date(lecture.last_watched_at).toLocaleString()}
                  </span>
                )}
              </div>
              <span className="font-mono font-semibold text-indigo-600">
                {lecture.watched_percentage.toFixed(1)}%
              </span>
            </div>
            <ProgressBar value={lecture.watched_percentage} />
          </div>

          {/* External study percentage updater */}
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex-1 space-y-1.5">
              <div className="flex items-center justify-between text-xs text-slate-700">
                <span className="flex items-center gap-1.5 font-medium">
                  <SlidersHorizontal className="w-3.5 h-3.5 text-cyan-600" />
                  Update progress manually (if studied outside platform)
                </span>
                <span className="font-mono font-semibold text-indigo-600">{manualPct}%</span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                value={manualPct}
                onChange={(e) => setDraftManualPct(Number(e.target.value))}
                className="w-full accent-indigo-600 cursor-pointer"
              />
            </div>
            <Button variant="secondary" size="sm" onClick={handleManualProgressSave} disabled={saving}>
              Save {manualPct}%
            </Button>
          </div>

          {/* Action Buttons & Auto-Unlocked PYQ Test */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant={lecture.status === "completed" ? "outline" : "success"}
                size="sm"
                onClick={handleToggleCompleted}
                disabled={saving}
              >
                <CheckCircle2 className="w-4 h-4" />
                {lecture.status === "completed" ? "Completed (Click to Reopen)" : "Mark Lecture Completed"}
              </Button>

              {!showResetConfirm ? (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setShowResetConfirm(true)}
                  className="text-slate-500 hover:text-rose-600"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  Reset Progress
                </Button>
              ) : (
                <div className="flex items-center gap-2 bg-rose-50 border border-rose-200 rounded-lg px-2.5 py-1">
                  <span className="text-xs text-rose-700">Reset to 0%?</span>
                  <Button variant="danger" size="sm" onClick={handleReset} disabled={saving}>
                    Confirm
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => setShowResetConfirm(false)}>
                    Cancel
                  </Button>
                </div>
              )}
            </div>

            {lecture.unlocked_test_id && (
              lecture.unlocked_test_unlocked ? (
                <Button
                  variant="primary"
                  size="md"
                  onClick={() => onStartTest(lecture.unlocked_test_id!)}
                >
                  <Unlock className="w-4 h-4" />
                  Attempt Subject PYQ Test
                </Button>
              ) : (
                <div className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border border-slate-200 bg-slate-100 text-xs text-slate-600">
                  <Lock className="w-3.5 h-3.5 text-amber-600" />
                  <span>Complete lecture to unlock PYQ Test</span>
                </div>
              )
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
