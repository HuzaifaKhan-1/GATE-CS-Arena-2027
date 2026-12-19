"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BookCheck,
  CheckCircle2,
  Clock,
  Cpu,
  FileText,
  NotebookPen,
  PlaySquare,
  Sparkles,
  Target,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";
import { AnalyticsDashboard, MistakeEntry, RevisionScheduleItem, VideoOverviewStats } from "@/lib/types";
import { formatDurationHMS } from "@/lib/utils";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, ProgressBar } from "@/components/ui/primitives";

export default function OverviewPage() {
  const [analytics, setAnalytics] = useState<AnalyticsDashboard | null>(null);
  const [videos, setVideos] = useState<VideoOverviewStats | null>(null);
  const [mistakes, setMistakes] = useState<MistakeEntry[]>([]);
  const [revisions, setRevisions] = useState<RevisionScheduleItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      api.get<AnalyticsDashboard>("/analytics"),
      api.get<VideoOverviewStats>("/lectures"),
      api.get<MistakeEntry[]>("/mistakes"),
      api.get<RevisionScheduleItem[]>("/mistakes/schedule"),
    ])
      .then(([ana, vids, mks, revs]) => {
        setAnalytics(ana);
        setVideos(vids);
        setMistakes(mks);
        setRevisions(revs.filter((r) => !r.completed));
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load dashboard"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="h-8 w-64 rounded-lg bg-slate-200" />
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 rounded-xl bg-slate-200" />
          ))}
        </div>
      </div>
    );
  }

  if (error || !analytics || !videos) {
    return (
      <Card className="p-6 border-rose-200 bg-rose-50">
        <h2 className="text-base font-semibold text-rose-700">Backend Connection Needed</h2>
        <p className="text-sm text-slate-700 mt-1">{error || "Could not connect to FastAPI backend."}</p>
        <p className="text-xs text-slate-500 mt-2">
          Ensure FastAPI is running on <code className="font-mono">http://127.0.0.1:8000</code>.
        </p>
      </Card>
    );
  }

  const resumeLecture =
    videos.lectures.find((l) => l.status === "in_progress") ||
    videos.lectures.find((l) => l.status === "not_started" && l.youtube_video_id) ||
    videos.lectures[0];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Badge variant="indigo">GATE CS 2027</Badge>
            <Badge variant="cyan">{analytics.total_pyqs_in_bank} Official PYQs (2020–2026)</Badge>
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900">
            Home
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Every lecture unlocks official PYQ practice. Every test sharpens your readiness.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link href="/lectures">
            <Button variant="primary" size="md">
              <PlaySquare className="w-4 h-4" />
              Continue Studying
            </Button>
          </Link>
          <Link href="/mocks">
            <Button variant="outline" size="md">
              <Cpu className="w-4 h-4" />
              Launch Full Mock
            </Button>
          </Link>
        </div>
      </div>

      {/* Top 4 Real-Time KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Total PYQs Solved</span>
            <FileText className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="flex items-baseline justify-between">
            <span className="text-2xl font-mono font-bold text-slate-900">
              {analytics.pyqs_solved_correctly}
              <span className="text-sm font-normal text-slate-500">
                {" "}
                / {analytics.total_pyqs_in_bank}
              </span>
            </span>
            <Badge variant={analytics.current_average_accuracy >= 70 ? "emerald" : "amber"}>
              {analytics.current_average_accuracy}% acc
            </Badge>
          </div>
          <ProgressBar
            value={
              analytics.total_pyqs_in_bank > 0
                ? (analytics.pyqs_solved_correctly / analytics.total_pyqs_in_bank) * 100
                : 0
            }
          />
          <p className="text-[11px] text-slate-500">
            {analytics.pyqs_attempted} attempted • {analytics.subject_tests_completed} subject tests •{" "}
            {analytics.full_mocks_completed} mocks
          </p>
        </Card>

        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Syllabus Completion</span>
            <BookCheck className="w-4 h-4 text-indigo-600" />
          </div>
          <div className="text-2xl font-mono font-bold text-slate-900">
            {analytics.syllabus_completion_percent}%
          </div>
          <ProgressBar value={analytics.syllabus_completion_percent} />
        </Card>

        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>One-Shot Lectures</span>
            <PlaySquare className="w-4 h-4 text-cyan-600" />
          </div>
          <div className="flex items-baseline justify-between">
            <span className="text-2xl font-mono font-bold text-slate-900">
              {videos.overall_completion_percent}%
            </span>
            <span className="text-xs text-slate-500">
              {videos.completed_lectures}/{videos.total_lectures} done
            </span>
          </div>
          <ProgressBar value={videos.overall_completion_percent} />
        </Card>

        <Card className="p-5 space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Readiness Index (Internal)</span>
            <Target className="w-4 h-4 text-amber-600" />
          </div>
          <div className="flex items-baseline justify-between">
            <span className="text-2xl font-mono font-bold text-slate-900">{analytics.readiness_score}/100</span>
            <Badge variant="indigo">{analytics.readiness_label}</Badge>
          </div>
          <p className="text-[11px] text-slate-500 line-clamp-2">
            Internal metric only — not an official rank prediction.
          </p>
        </Card>
      </div>

      {/* Subject-Wise PYQ Coverage & Solved Statistics */}
      <Card>
        <CardHeader className="flex-row flex-wrap items-center justify-between gap-3">
          <div>
            <CardTitle>Subject-Wise PYQ Progress (2020–2026)</CardTitle>
            <CardDescription>
              Solved vs. total official GATE CS questions available per subject ({analytics.pyqs_solved_correctly} solved / {analytics.total_pyqs_in_bank} total)
            </CardDescription>
          </div>
          <Link href="/pyqs">
            <Button variant="outline" size="sm">
              Practice PYQs <ArrowRight className="w-3.5 h-3.5" />
            </Button>
          </Link>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3">
            {analytics.subject_analytics.map((s) => {
              const solvedPct =
                s.pyq_total > 0 ? Math.round((s.pyq_solved / s.pyq_total) * 100) : 0;
              return (
                <Link
                  key={s.subject_id}
                  href={`/pyqs?subject_id=${s.subject_id}`}
                  prefetch={false}
                  className="group rounded-xl border border-slate-200 bg-slate-50/70 hover:bg-white hover:border-indigo-300 p-3.5 transition-all space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-800 group-hover:text-indigo-700 truncate">
                      {s.subject_name}
                    </span>
                    {s.code && (
                      <Badge variant="default" className="text-[10px] shrink-0">
                        {s.code}
                      </Badge>
                    )}
                  </div>

                  <div className="flex items-baseline justify-between text-xs">
                    <span className="font-mono font-bold text-slate-900">
                      {s.pyq_solved}
                      <span className="font-normal text-slate-500"> / {s.pyq_total} solved</span>
                    </span>
                    <span className="font-mono text-[11px] text-indigo-600 font-semibold">
                      {solvedPct}%
                    </span>
                  </div>

                  <ProgressBar value={solvedPct} className="h-1.5" />

                  <div className="flex items-center justify-between text-[11px] text-slate-500">
                    <span>Attempted: {s.pyq_attempted}</span>
                    <span>
                      {s.pyq_attempted > 0 ? `Acc: ${s.accuracy}%` : `Video: ${s.video_progress}%`}
                    </span>
                  </div>
                </Link>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Main Split: Active Lecture & Study Trend */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-5 flex flex-col justify-between">
          <CardHeader>
            <div className="flex items-center justify-between">
              <Badge variant="cyan">Next in Your Cycle</Badge>
              <span className="text-xs text-slate-500 flex items-center gap-1">
                <Clock className="w-3.5 h-3.5" />
                {formatDurationHMS(videos.total_watched_seconds)} studied
              </span>
            </div>
            <CardTitle className="pt-2">{resumeLecture?.title || "Start Watching"}</CardTitle>
            <CardDescription>
              {resumeLecture?.subject_name} • {resumeLecture?.instructor}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {resumeLecture && (
              <>
                <div className="space-y-1.5">
                  <div className="flex justify-between text-xs text-slate-500">
                    <span>
                      {formatDurationHMS(resumeLecture.watched_seconds)} /{" "}
                      {formatDurationHMS(resumeLecture.duration_seconds)}
                    </span>
                    <span className="font-mono font-semibold text-indigo-600">
                      {resumeLecture.watched_percentage.toFixed(1)}%
                    </span>
                  </div>
                  <ProgressBar value={resumeLecture.watched_percentage} />
                </div>

                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
                  Completing this lecture automatically unlocks its{" "}
                  <strong className="text-slate-900">Subject PYQ Test</strong>.
                </div>

                <div className="flex gap-2">
                  <Link href={`/lectures?lecture=${resumeLecture.id}`} className="flex-1">
                    <Button variant="primary" className="w-full">
                      {resumeLecture.status === "in_progress" ? "Resume Lecture" : "Start Lecture"}
                      <ArrowRight className="w-4 h-4" />
                    </Button>
                  </Link>
                  <Link href="/subject-tests">
                    <Button variant="outline">Tests</Button>
                  </Link>
                </div>
              </>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle>Daily Study Activity (Last 14 Days)</CardTitle>
            <CardDescription>
              Combined hours across video lectures, PYQ tests, and full mocks
            </CardDescription>
          </CardHeader>
          <CardContent className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={analytics.daily_study_chart}>
                <defs>
                  <linearGradient id="studyGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#4f46e5" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#4f46e5" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fill: "#64748b", fontSize: 11 }} />
                <YAxis tick={{ fill: "#64748b", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#ffffff",
                    borderColor: "#e2e8f0",
                    color: "#0f172a",
                    fontSize: "12px",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="total_hours"
                  name="Hours"
                  stroke="#4f46e5"
                  fillOpacity={1}
                  fill="url(#studyGrad)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      {/* Bottom: Mistake Notebook & Scheduled Revisions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <NotebookPen className="w-4 h-4 text-rose-600" />
                Mistake Notebook
              </CardTitle>
              <CardDescription>
                {mistakes.filter((m) => m.revision_status !== "mastered").length} questions need revision
              </CardDescription>
            </div>
            <Link href="/mistakes">
              <Button variant="ghost" size="sm">
                Open All <ArrowRight className="w-3.5 h-3.5" />
              </Button>
            </Link>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {mistakes.length === 0 ? (
              <div className="text-xs text-slate-500 py-4 text-center">
                No mistakes logged yet. Any incorrect test answers will appear here automatically.
              </div>
            ) : (
              mistakes.slice(0, 4).map((m) => (
                <div
                  key={m.id}
                  className="rounded-lg border border-slate-200 bg-slate-50 p-3 flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 text-xs">
                      <Badge variant="default">
                        {m.question.exam_year} {m.question.question_number}
                      </Badge>
                      <span className="text-slate-500 truncate">{m.question.subject_name}</span>
                    </div>
                    <p className="text-xs text-slate-800 truncate mt-1">
                      {m.question.question_text}
                    </p>
                  </div>
                  <Badge variant={m.revision_status === "mastered" ? "emerald" : "rose"}>
                    {m.failed_attempts}x missed
                  </Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-cyan-600" />
                Scheduled Spaced Revisions
              </CardTitle>
              <CardDescription>2-day & 7-day revision queue from test results</CardDescription>
            </div>
            <Link href="/mistakes">
              <Button variant="ghost" size="sm">
                Manage <ArrowRight className="w-3.5 h-3.5" />
              </Button>
            </Link>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {revisions.length === 0 ? (
              <div className="text-xs text-slate-500 py-4 text-center">
                No pending scheduled revisions. Schedule missed questions from any test result page.
              </div>
            ) : (
              revisions.slice(0, 4).map((r) => (
                <div
                  key={r.id}
                  className="rounded-lg border border-slate-200 bg-slate-50 p-3 flex items-center justify-between gap-3 text-xs"
                >
                  <div className="min-w-0">
                    <div className="font-medium text-slate-800 truncate">
                      {r.subject_name} • GATE {r.exam_year} {r.question_number}
                    </div>
                    <div className="text-slate-500 truncate mt-0.5">{r.question_text}</div>
                  </div>
                  <Badge variant="cyan">
                    <CheckCircle2 className="w-3 h-3" /> {r.interval_days}d due{" "}
                    {new Date(r.scheduled_for).toLocaleDateString()}
                  </Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
