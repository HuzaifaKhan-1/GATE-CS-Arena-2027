"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { CheckCircle2, Clock, ListVideo, Lock, PlayCircle, Sparkles, Unlock } from "lucide-react";
import { api } from "@/lib/api";
import { VideoLecture, VideoOverviewStats } from "@/lib/types";
import { cn, formatDurationHMS } from "@/lib/utils";
import { YouTubeTrackerPlayer } from "@/components/video/YouTubeTrackerPlayer";
import { LiveShortNotesPanel } from "@/components/video/LiveShortNotesPanel";
import { Badge, Card, ProgressBar } from "@/components/ui/primitives";

function LecturesContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialId = Number(searchParams.get("lecture") || 0);

  const [stats, setStats] = useState<VideoOverviewStats | null>(null);
  const [selectedId, setSelectedId] = useState<number>(initialId);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [rightTab, setRightTab] = useState<"notes" | "playlist">("notes");
  const [liveTimeSeconds, setLiveTimeSeconds] = useState<number>(0);
  const [liveIsPlaying, setLiveIsPlaying] = useState<boolean>(false);
  const [seekToRequest, setSeekToRequest] = useState<{ seconds: number; nonce: number } | null>(null);
  const [notesRefreshSignal, setNotesRefreshSignal] = useState<number>(0);
  const [playerElement, setPlayerElement] = useState<HTMLDivElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .get<VideoOverviewStats>("/lectures")
      .then((data) => {
        if (cancelled) return;
        setStats(data);
        const target =
          (initialId ? data.lectures.find((l) => l.id === initialId) : undefined) ||
          data.lectures[0];
        if (target) {
          setSelectedId(target.id);
          setLiveTimeSeconds(target.last_position_seconds || 0);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load lectures");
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
  }, [initialId]);

  const handleUpdated = (updated: VideoLecture) => {
    setStats((prev) => {
      if (!prev) return prev;
      const nextLectures = prev.lectures.map((l) => (l.id === updated.id ? updated : l));
      const totalDur = nextLectures.reduce((acc, l) => acc + (l.duration_seconds > 0 ? l.duration_seconds : 0), 0);
      const totalWatched = nextLectures.reduce(
        (acc, l) => acc + (l.duration_seconds > 0 ? Math.min(l.watched_seconds, l.duration_seconds) : 0),
        0
      );
      const completedCount = nextLectures.filter((l) => l.status === "completed").length;
      return {
        overall_completion_percent: totalDur > 0 ? Number(((totalWatched / totalDur) * 100).toFixed(1)) : 0,
        total_duration_seconds: totalDur,
        total_watched_seconds: totalWatched,
        total_remaining_seconds: Math.max(0, totalDur - totalWatched),
        completed_lectures: completedCount,
        pending_lectures: nextLectures.length - completedCount,
        total_lectures: nextLectures.length,
        lectures: nextLectures,
      };
    });
  };

  const handleStartTest = async (testId: string) => {
    try {
      const session = await api.post<{ attempt_id: string }>(`/tests/${testId}/start`);
      router.push(`/test/${session.attempt_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start unlocked test");
    }
  };

  const handleTimeUpdate = useCallback((seconds: number, playing: boolean) => {
    setLiveTimeSeconds(seconds);
    setLiveIsPlaying(playing);
  }, []);

  const handleSeekTo = useCallback((seconds: number) => {
    setSeekToRequest({ seconds, nonce: Date.now() });
    setLiveTimeSeconds(seconds);
  }, []);

  const handleSelectLecture = (lec: VideoLecture) => {
    setSelectedId(lec.id);
    setLiveTimeSeconds(lec.last_position_seconds || 0);
    setLiveIsPlaying(false);
  };

  if (loading) {
    return <div className="h-96 rounded-xl bg-slate-200 animate-pulse" />;
  }

  if (!stats) {
    return (
      <Card className="p-6 text-rose-700 border-rose-200 bg-rose-50">
        {error || "Unable to load lectures."}
      </Card>
    );
  }

  const activeLecture = stats.lectures.find((l) => l.id === selectedId) || stats.lectures[0];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Video Lecture Tracker & Live Notes</h1>
          <p className="text-sm text-slate-500 mt-1">
            Watch KnowledgeGATE One-Shot lectures with automatic, colorful short notes, formulas &amp; short tricks synced live—and export to PDF anytime.
          </p>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg border border-rose-200 bg-rose-50 text-xs text-rose-700">
          {error}
        </div>
      )}

      {/* Overall Video Metrics */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        <Card className="p-4 col-span-2 lg:col-span-1 space-y-2">
          <div className="text-xs text-slate-500">Overall Completion</div>
          <div className="text-2xl font-mono font-bold text-indigo-600">
            {stats.overall_completion_percent}%
          </div>
          <ProgressBar value={stats.overall_completion_percent} />
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Hours Studied</div>
          <div className="text-xl font-mono font-bold text-emerald-600 mt-1">
            {formatDurationHMS(stats.total_watched_seconds)}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Hours Remaining</div>
          <div className="text-xl font-mono font-bold text-slate-800 mt-1">
            {formatDurationHMS(stats.total_remaining_seconds)}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Completed Lectures</div>
          <div className="text-xl font-mono font-bold text-cyan-700 mt-1">
            {stats.completed_lectures} / {stats.total_lectures}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Pending Lectures</div>
          <div className="text-xl font-mono font-bold text-amber-600 mt-1">
            {stats.pending_lectures}
          </div>
        </Card>
      </div>

      {/* Quick Lecture Switcher Strip (keeps Live Notes visible beside video!) */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1">
        {stats.lectures.map((lec) => {
          const selected = lec.id === activeLecture?.id;
          return (
            <button
              key={lec.id}
              type="button"
              onClick={() => handleSelectLecture(lec)}
              className={cn(
                "shrink-0 inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-all cursor-pointer",
                selected
                  ? "border-indigo-600 bg-indigo-600 text-white shadow-xs"
                  : "border-slate-200 bg-white text-slate-700 hover:border-indigo-300 hover:bg-indigo-50/40"
              )}
            >
              <span
                className={cn(
                  "px-1.5 py-0.5 rounded text-[10px] font-bold",
                  selected ? "bg-white/20 text-white" : "bg-slate-100 text-slate-700"
                )}
              >
                {lec.subject_code}
              </span>
              <span className="max-w-[160px] truncate">{lec.title}</span>
              {lec.status === "completed" && (
                <CheckCircle2
                  className={cn("w-3.5 h-3.5 shrink-0", selected ? "text-emerald-200" : "text-emerald-600")}
                />
              )}
            </button>
          );
        })}
      </div>

      {/* Player + Live Dynamic Short Notes Split */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-7">
          {activeLecture && (
            <YouTubeTrackerPlayer
              key={activeLecture.id}
              lecture={activeLecture}
              onUpdated={handleUpdated}
              onStartTest={handleStartTest}
              onTimeUpdate={handleTimeUpdate}
              seekToRequest={seekToRequest}
              onUrlSaved={() => setNotesRefreshSignal((n) => n + 1)}
              onPlayerContainerReady={setPlayerElement}
            />
          )}
        </div>

        <div className="lg:col-span-5 space-y-3 lg:sticky lg:top-4">
          {/* Right Pane Tab Switcher: Live Short Notes (default) vs Full Playlist */}
          <div className="grid grid-cols-2 gap-1.5 rounded-xl border border-slate-200 bg-white p-1 shadow-2xs">
            <button
              type="button"
              onClick={() => setRightTab("notes")}
              className={cn(
                "flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition-all cursor-pointer",
                rightTab === "notes"
                  ? "bg-gradient-to-r from-indigo-600 to-violet-600 text-white shadow-xs"
                  : "text-slate-600 hover:bg-slate-100"
              )}
            >
              <Sparkles className="w-3.5 h-3.5" />
              Live Short Notes
            </button>
            <button
              type="button"
              onClick={() => setRightTab("playlist")}
              className={cn(
                "flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition-all cursor-pointer",
                rightTab === "playlist"
                  ? "bg-slate-900 text-white shadow-xs"
                  : "text-slate-600 hover:bg-slate-100"
              )}
            >
              <ListVideo className="w-3.5 h-3.5" />
              All Lectures ({stats.lectures.length})
            </button>
          </div>

          {rightTab === "notes" && activeLecture ? (
            <LiveShortNotesPanel
              key={activeLecture.id}
              lecture={activeLecture}
              currentTimeSeconds={liveTimeSeconds}
              isPlaying={liveIsPlaying}
              onSeekTo={handleSeekTo}
              refreshSignal={notesRefreshSignal}
              playerElement={playerElement}
            />
          ) : (
            <div className="space-y-2.5 max-h-[760px] overflow-y-auto pr-1">
              {stats.lectures.map((lec) => {
                const selected = lec.id === activeLecture?.id;
                return (
                  <button
                    key={lec.id}
                    onClick={() => handleSelectLecture(lec)}
                    className={cn(
                      "w-full text-left rounded-xl border p-3.5 transition-all cursor-pointer space-y-2",
                      selected
                        ? "border-indigo-500 bg-indigo-50/70 shadow-xs"
                        : "border-slate-200 bg-white hover:border-slate-300"
                    )}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5 mb-1">
                          <Badge variant="default" className="text-[10px]">
                            {lec.subject_code}
                          </Badge>
                          {lec.is_custom_url_slot && !lec.youtube_video_id && (
                            <Badge variant="amber" className="text-[10px]">
                              Add URL
                            </Badge>
                          )}
                        </div>
                        <div className="text-sm font-semibold text-slate-900 truncate">
                          {lec.title}
                        </div>
                      </div>

                      {lec.status === "completed" ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                      ) : lec.status === "in_progress" ? (
                        <PlayCircle className="w-4 h-4 text-amber-500 shrink-0 mt-0.5" />
                      ) : (
                        <Clock className="w-4 h-4 text-slate-400 shrink-0 mt-0.5" />
                      )}
                    </div>

                    <ProgressBar value={lec.watched_percentage} className="h-1.5" />

                    <div className="flex items-center justify-between text-[11px] text-slate-500">
                      <span className="font-mono">
                        {lec.duration_seconds > 0
                          ? `${formatDurationHMS(lec.watched_seconds)} / ${formatDurationHMS(
                              lec.duration_seconds
                            )}`
                          : "Duration unset"}
                      </span>
                      <span className="flex items-center gap-1">
                        {lec.unlocked_test_unlocked ? (
                          <span className="text-emerald-600 font-medium flex items-center gap-1">
                            <Unlock className="w-3 h-3" /> Test Unlocked
                          </span>
                        ) : (
                          <span className="text-slate-400 flex items-center gap-1">
                            <Lock className="w-3 h-3" /> Test Locked
                          </span>
                        )}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function LecturesPage() {
  return (
    <React.Suspense fallback={<div className="h-96 rounded-xl bg-slate-200 animate-pulse" />}>
      <LecturesContent />
    </React.Suspense>
  );
}
