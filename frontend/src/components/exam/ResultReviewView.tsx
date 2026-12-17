"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import {
  Bookmark,
  BookmarkCheck,
  CalendarClock,
  CheckCircle2,
  ExternalLink,
  RotateCcw,
  Sparkles,
  XCircle,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, MEDIA_BASE } from "@/lib/api";
import { AttemptResult, TestSummary } from "@/lib/types";
import { cn, formatAnswerDisplay, formatDurationHMS } from "@/lib/utils";
import { MathText } from "@/components/math/MathText";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/primitives";

export function ResultReviewView({ initialResult }: { initialResult: AttemptResult }) {
  const router = useRouter();
  const [result, setResult] = useState<AttemptResult>(initialResult);
  const [filter, setFilter] = useState<"all" | "incorrect" | "correct" | "unattempted" | "bookmarked">("all");
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [scheduleToast, setScheduleToast] = useState<string | null>(null);

  const subjectChartData = Object.values(result.subject_breakdown).map((s) => ({
    name: s.subject_name.length > 16 ? s.subject_name.slice(0, 15) + "…" : s.subject_name,
    accuracy: s.accuracy,
    marks: s.marks_obtained,
  }));

  const topicRows = Object.values(result.topic_breakdown);

  const filteredItems = result.review_items.filter((item) => {
    if (filter === "incorrect") return item.is_correct === false;
    if (filter === "correct") return item.is_correct === true;
    if (filter === "unattempted") return item.is_correct === null;
    if (filter === "bookmarked") return item.question.is_bookmarked;
    return true;
  });

  const handleReattemptSame = async () => {
    setBusyAction("same");
    try {
      const session = await api.post<{ attempt_id: string }>(`/tests/${result.test_id}/start?force_new=true`);
      router.push(`/test/${session.attempt_id}`);
    } finally {
      setBusyAction(null);
    }
  };

  const handleDerivedTest = async (mode: "incorrect" | "bookmarked" | "fresh") => {
    setBusyAction(mode);
    try {
      const derived = await api.post<TestSummary>(
        `/tests/attempts/${result.attempt_id}/derived?mode=${mode}`
      );
      const session = await api.post<{ attempt_id: string }>(`/tests/${derived.id}/start`);
      router.push(`/test/${session.attempt_id}`);
    } catch (err) {
      setScheduleToast(err instanceof Error ? err.message : "Could not generate derived test");
    } finally {
      setBusyAction(null);
    }
  };

  const handleScheduleRevision = async () => {
    const wrongIds = result.review_items
      .filter((r) => r.is_correct === false)
      .map((r) => r.question.id);
    if (wrongIds.length === 0) {
      setScheduleToast("No incorrect questions to schedule!");
      return;
    }
    setBusyAction("schedule");
    try {
      const res = await api.post<{ scheduled_items: number }>("/mistakes/schedule", {
        question_ids: wrongIds,
        source_attempt_id: result.attempt_id,
        intervals: [2, 7],
      });
      setScheduleToast(`Scheduled ${wrongIds.length} questions for 2-day & 7-day spaced revision (${res.scheduled_items} reminders).`);
    } finally {
      setBusyAction(null);
    }
  };

  const toggleBookmark = async (qid: number) => {
    const res = await api.post<{ is_bookmarked: boolean }>(`/pyqs/${qid}/bookmark`);
    setResult((prev) => ({
      ...prev,
      review_items: prev.review_items.map((it) =>
        it.question.id === qid
          ? { ...it, question: { ...it.question, is_bookmarked: res.is_bookmarked } }
          : it
      ),
    }));
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Badge variant="indigo">Attempt #{result.attempt_number}</Badge>
            <Badge variant="default">{result.test_type}</Badge>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">{result.test_title} — Result</h1>
          <p className="text-xs text-slate-500 mt-1">
            Submitted {result.submitted_at ? new Date(result.submitted_at).toLocaleString() : ""} • Time:{" "}
            {formatDurationHMS(result.time_consumed_seconds)}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={handleReattemptSame} disabled={busyAction !== null}>
            <RotateCcw className="w-3.5 h-3.5" />
            Reattempt Same Test
          </Button>
          {result.incorrect_count > 0 && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => handleDerivedTest("incorrect")}
              disabled={busyAction !== null}
            >
              Attempt Incorrect ({result.incorrect_count})
            </Button>
          )}
          <Button
            variant="secondary"
            size="sm"
            onClick={() => handleDerivedTest("bookmarked")}
            disabled={busyAction !== null}
          >
            Attempt Bookmarked
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => handleDerivedTest("fresh")}
            disabled={busyAction !== null}
          >
            Fresh PYQ Set
          </Button>
        </div>
      </div>

      {scheduleToast && (
        <div className="p-3 rounded-xl border border-indigo-200 bg-indigo-50 text-xs text-indigo-800">
          {scheduleToast}
        </div>
      )}

      {/* Key Metrics */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
        <Card className="p-4">
          <div className="text-xs text-slate-500">Score</div>
          <div className="text-xl font-mono font-bold text-indigo-600 mt-1">
            {result.marks_obtained} / {result.max_marks}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Accuracy</div>
          <div className="text-xl font-mono font-bold text-cyan-700 mt-1">
            {result.accuracy_percentage}%
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Attempted</div>
          <div className="text-xl font-mono font-bold text-slate-900 mt-1">
            {result.attempted_count} / {result.total_questions}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Correct</div>
          <div className="text-xl font-mono font-bold text-emerald-600 mt-1">
            {result.correct_count}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Incorrect</div>
          <div className="text-xl font-mono font-bold text-rose-600 mt-1">
            {result.incorrect_count}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Unattempted</div>
          <div className="text-xl font-mono font-bold text-slate-500 mt-1">
            {result.unattempted_count}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Negative Marks</div>
          <div className="text-xl font-mono font-bold text-amber-600 mt-1">
            -{result.negative_marks}
          </div>
        </Card>
      </div>

      {/* Intelligent Personalized Recommendation */}
      <Card className="border-indigo-200 bg-gradient-to-br from-indigo-50/70 via-white to-white">
        <CardContent className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-indigo-700">
              <Sparkles className="w-4 h-4" />
              <span>Intelligent Next-Step Recommendation</span>
            </div>
            <h3 className="text-base font-semibold text-slate-900">
              {result.recommendation?.headline || "Performance Analysis"}
            </h3>
            <p className="text-sm text-slate-700 leading-relaxed max-w-3xl">
              {result.recommendation?.summary}
            </p>
          </div>
          {result.incorrect_count > 0 && (
            <Button
              variant="outline"
              size="sm"
              className="shrink-0"
              onClick={handleScheduleRevision}
              disabled={busyAction !== null}
            >
              <CalendarClock className="w-4 h-4 text-cyan-600" />
              Schedule 2d & 7d Revision
            </Button>
          )}
        </CardContent>
      </Card>

      {/* Subject & Topic Performance */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Subject-wise Accuracy (%)</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={subjectChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fill: "#64748b", fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fill: "#64748b", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#ffffff",
                    borderColor: "#e2e8f0",
                    color: "#0f172a",
                    fontSize: "12px",
                  }}
                />
                <Bar dataKey="accuracy" fill="#4f46e5" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Topic-wise Breakdown</CardTitle>
          </CardHeader>
          <CardContent className="max-h-64 overflow-y-auto space-y-2">
            {topicRows.map((t, idx) => (
              <div
                key={idx}
                className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              >
                <div className="min-w-0">
                  <div className="font-medium text-slate-800 truncate">{t.topic_name}</div>
                  <div className="text-[11px] text-slate-500">{t.subject_name}</div>
                </div>
                <div className="flex items-center gap-3 shrink-0 font-mono">
                  <span className="text-emerald-600">{t.correct}✓</span>
                  <span className="text-rose-600">{t.incorrect}✗</span>
                  <Badge variant={t.accuracy >= 70 ? "emerald" : t.accuracy >= 50 ? "amber" : "rose"}>
                    {t.accuracy}%
                  </Badge>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Question-by-Question Answer Review */}
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-semibold text-slate-900">Detailed Answer Review</h2>
          <div className="flex flex-wrap gap-1.5">
            {(
              [
                ["all", `All (${result.review_items.length})`],
                ["incorrect", `Incorrect (${result.incorrect_count})`],
                ["correct", `Correct (${result.correct_count})`],
                ["unattempted", `Unattempted (${result.unattempted_count})`],
                ["bookmarked", "Bookmarked"],
              ] as const
            ).map(([key, lbl]) => (
              <Button
                key={key}
                variant={filter === key ? "primary" : "outline"}
                size="sm"
                onClick={() => setFilter(key)}
              >
                {lbl}
              </Button>
            ))}
          </div>
        </div>

        <div className="space-y-4">
          {filteredItems.map((item) => {
            const q = item.question;
            const statusBorder =
              item.is_correct === true
                ? "border-emerald-200"
                : item.is_correct === false
                ? "border-rose-300 bg-rose-50/40"
                : "border-slate-200";

            return (
              <Card key={q.id} className={cn("p-5 space-y-4", statusBorder)}>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-slate-600">
                      #{item.order}
                    </span>
                    {item.is_correct === true && (
                      <Badge variant="emerald">
                        <CheckCircle2 className="w-3 h-3" /> Correct (+{item.marks_awarded})
                      </Badge>
                    )}
                    {item.is_correct === false && (
                      <Badge variant="rose">
                        <XCircle className="w-3 h-3" /> Incorrect ({item.marks_awarded})
                      </Badge>
                    )}
                    {item.is_correct === null && <Badge variant="default">Unattempted (0)</Badge>}
                    <Badge variant="indigo">{q.question_type}</Badge>
                    <Badge variant="default">
                      GATE {q.exam_year} {q.paper_set} {q.question_number}
                    </Badge>
                    <Badge variant="cyan">
                      {q.subject_name}
                      {q.topic_name ? ` • ${q.topic_name}` : ""}
                    </Badge>
                  </div>

                  <div className="flex items-center gap-2">
                    {q.source_reference_url && (
                      <a
                        href={q.source_reference_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-indigo-600"
                      >
                        <ExternalLink className="w-3.5 h-3.5" /> Official Source
                      </a>
                    )}
                    <Button variant="ghost" size="sm" onClick={() => toggleBookmark(q.id)}>
                      {q.is_bookmarked ? (
                        <BookmarkCheck className="w-4 h-4 text-amber-500" />
                      ) : (
                        <Bookmark className="w-4 h-4" />
                      )}
                    </Button>
                  </div>
                </div>

                <MathText text={q.question_text} className="text-sm text-slate-900" />

                {q.image_urls && q.image_urls.length > 0 && (
                  <div className="flex flex-wrap gap-3">
                    {q.image_urls.map((u, i) => (
                      <div key={i} className="rounded-lg border border-slate-200 bg-white p-2 max-w-full">
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img
                          src={u.startsWith("http") ? u : `${MEDIA_BASE}${u}`}
                          alt={`Figure for ${q.question_number}`}
                          className="max-h-72 object-contain"
                        />
                      </div>
                    ))}
                  </div>
                )}

                {q.options.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {q.options.map((o) => (
                      <div
                        key={o.label}
                        className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs flex gap-2"
                      >
                        <span className="font-mono font-semibold text-slate-500">({o.label})</span>
                        <MathText text={o.text} className="text-slate-800" />
                      </div>
                    ))}
                  </div>
                )}

                <div className="flex flex-wrap gap-6 text-xs pt-2 border-t border-slate-200">
                  <div>
                    <span className="text-slate-500">Your Answer: </span>
                    <span
                      className={cn(
                        "font-mono font-semibold",
                        item.is_correct === true
                          ? "text-emerald-600"
                          : item.is_correct === false
                          ? "text-rose-600"
                          : "text-slate-500"
                      )}
                    >
                      {formatAnswerDisplay(item.submitted_answer)}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500">Official Answer: </span>
                    <span className="font-mono font-semibold text-emerald-700">
                      {formatAnswerDisplay(q.correct_answer)}
                    </span>
                  </div>
                </div>

                {q.explanation ? (
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-xs space-y-1">
                    <div className="flex items-center justify-between text-slate-500">
                      <span className="font-semibold text-slate-800">Step-by-Step Explanation</span>
                      <Badge variant="default">
                        {q.explanation_type === "official"
                          ? "Official Explanation"
                          : "AI-Generated Educational Explanation"}
                      </Badge>
                    </div>
                    <MathText text={q.explanation} className="text-slate-700" />
                  </div>
                ) : (
                  <div className="text-xs text-slate-500 italic">
                    Verified against official GATE {q.exam_year} ({q.paper_set}) Answer Key. Step-by-step explanation not yet attached.
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      </div>
    </div>
  );
}
