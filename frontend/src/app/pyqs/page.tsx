"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Bookmark,
  BookmarkCheck,
  CheckCircle2,
  ExternalLink,
  Filter,
  Play,
  Sliders,
  Upload,
  XCircle,
} from "lucide-react";
import { api, MEDIA_BASE } from "@/lib/api";
import { PYQQuestion, Subject, SyllabusSummary, TestSummary } from "@/lib/types";
import { cn, formatAnswerDisplay } from "@/lib/utils";
import { MathText } from "@/components/math/MathText";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, Select } from "@/components/ui/primitives";

function PYQPracticeContent({ initialSubject }: { initialSubject: string }) {
  const router = useRouter();

  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [years, setYears] = useState<number[]>([]);
  const [questions, setQuestions] = useState<PYQQuestion[]>([]);
  const [loading, setLoading] = useState(true);

  // Filters
  const [subjectId, setSubjectId] = useState<string>(initialSubject);
  const [topicId, setTopicId] = useState<string>("");
  const [examYear, setExamYear] = useState<string>("");
  const [qType, setQType] = useState<string>("");
  const [marks, setMarks] = useState<string>("");
  const [attemptStatus, setAttemptStatus] = useState<string>("");
  const [bookmarkedOnly, setBookmarkedOnly] = useState(false);

  // Inline solving state per question
  const [answers, setAnswers] = useState<Record<number, unknown>>({});
  const [checkResults, setCheckResults] = useState<
    Record<number, { is_correct: boolean; marks_awarded: number; correct_answer: unknown; explanation?: string | null; explanation_type: string }>
  >({});

  // Custom test modal
  const [showCustomModal, setShowCustomModal] = useState(false);
  const [customTitle, setCustomTitle] = useState("Custom PYQ Practice Set");
  const [customLimit, setCustomLimit] = useState(15);
  const [customDuration, setCustomDuration] = useState(45);
  const [onlyUnattempted, setOnlyUnattempted] = useState(false);
  const [onlyWeakTopics, setOnlyWeakTopics] = useState(false);
  const [creatingTest, setCreatingTest] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      api.get<SyllabusSummary>("/syllabus"),
      api.get<number[]>("/pyqs/years"),
    ]).then(([syl, yrs]) => {
      setSubjects(syl.subjects);
      setYears(yrs);
    });
  }, []);

  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams();
    if (subjectId) params.set("subject_id", subjectId);
    if (topicId) params.set("topic_id", topicId);
    if (examYear) params.set("exam_year", examYear);
    if (qType) params.set("question_type", qType);
    if (marks) params.set("marks", marks);
    if (attemptStatus) params.set("attempt_status", attemptStatus);
    if (bookmarkedOnly) params.set("bookmarked_only", "true");
    params.set("limit", "60");

    api
      .get<PYQQuestion[]>(`/pyqs?${params.toString()}`)
      .then((qs) => {
        if (!cancelled) {
          setQuestions(qs);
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
  }, [subjectId, topicId, examYear, qType, marks, attemptStatus, bookmarkedOnly]);

  const selectedSubject = subjects.find((s) => String(s.id) === subjectId);

  const handleCheck = async (q: PYQQuestion) => {
    const ans = answers[q.id];
    setErrorMsg(null);
    try {
      const res = await api.post<{
        is_correct: boolean;
        marks_awarded: number;
        correct_answer: unknown;
        explanation?: string | null;
        explanation_type: string;
      }>(`/pyqs/${q.id}/check`, { answer: ans });
      setCheckResults((prev) => ({ ...prev, [q.id]: res }));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not evaluate question");
    }
  };

  const handleBookmark = async (qid: number) => {
    const res = await api.post<{ is_bookmarked: boolean }>(`/pyqs/${qid}/bookmark`);
    setQuestions((prev) =>
      prev.map((q) => (q.id === qid ? { ...q, is_bookmarked: res.is_bookmarked } : q))
    );
  };

  const handleCreateCustomTest = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreatingTest(true);
    setErrorMsg(null);
    try {
      const test = await api.post<TestSummary>("/pyqs/custom-test", {
        title: customTitle,
        subject_ids: subjectId ? [Number(subjectId)] : [],
        topic_ids: topicId ? [Number(topicId)] : [],
        exam_years: examYear ? [Number(examYear)] : [],
        question_types: qType ? [qType] : [],
        marks_filter: marks ? [Number(marks)] : null,
        only_unattempted: onlyUnattempted,
        only_weak_topics: onlyWeakTopics,
        question_limit: customLimit,
        duration_minutes: customDuration,
      });
      const session = await api.post<{ attempt_id: string }>(`/tests/${test.id}/start`);
      router.push(`/test/${session.attempt_id}`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to create custom test");
      setCreatingTest(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Official GATE CS PYQ Practice Bank</h1>
          <p className="text-sm text-slate-500 mt-1">
            Solve authentic GATE previous-year questions by subject, topic, year, or type, or build custom timed tests.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link href="/pyqs/import">
            <Button variant="outline" size="md">
              <Upload className="w-4 h-4" />
              Import Official PDFs
            </Button>
          </Link>
          <Button variant="primary" size="md" onClick={() => setShowCustomModal(true)}>
            <Sliders className="w-4 h-4" />
            Create Custom Practice Test
          </Button>
        </div>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-xl border border-rose-200 bg-rose-50 text-xs text-rose-700">
          {errorMsg}
        </div>
      )}

      {/* Filters Card */}
      <Card className="p-4">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
          <Filter className="w-3.5 h-3.5" />
          <span>Question Bank Filters</span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
          <Select
            value={subjectId}
            onChange={(e) => {
              const nextVal = e.target.value;
              setLoading(true);
              setSubjectId(nextVal);
              setTopicId("");
              router.replace(nextVal ? `/pyqs?subject_id=${nextVal}` : "/pyqs", { scroll: false });
            }}
          >
            <option value="">All Subjects</option>
            {subjectId && !subjects.some((s) => String(s.id) === subjectId) && (
              <option value={subjectId}>Loading subject...</option>
            )}
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </Select>

          <Select value={topicId} onChange={(e) => setTopicId(e.target.value)} disabled={!selectedSubject}>
            <option value="">All Topics</option>
            {selectedSubject?.topics.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </Select>

          <Select value={examYear} onChange={(e) => setExamYear(e.target.value)}>
            <option value="">All Years</option>
            {years.map((y) => (
              <option key={y} value={y}>
                GATE {y}
              </option>
            ))}
          </Select>

          <Select value={qType} onChange={(e) => setQType(e.target.value)}>
            <option value="">MCQ / MSQ / NAT</option>
            <option value="MCQ">MCQ</option>
            <option value="MSQ">MSQ</option>
            <option value="NAT">NAT</option>
          </Select>

          <Select value={marks} onChange={(e) => setMarks(e.target.value)}>
            <option value="">1 & 2 Marks</option>
            <option value="1">1 Mark</option>
            <option value="2">2 Marks</option>
          </Select>

          <Select value={attemptStatus} onChange={(e) => setAttemptStatus(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="unattempted">Unattempted</option>
            <option value="attempted">Attempted</option>
            <option value="correct">Correct</option>
            <option value="incorrect">Incorrect</option>
          </Select>
        </div>

        <div className="flex items-center justify-between mt-3 pt-3 border-t border-slate-200 text-xs">
          <label className="flex items-center gap-2 text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={bookmarkedOnly}
              onChange={(e) => setBookmarkedOnly(e.target.checked)}
              className="accent-indigo-600"
            />
            Bookmarked Questions Only
          </label>
          <span className="text-slate-500 font-mono">Showing {questions.length} PYQs</span>
        </div>
      </Card>

      {/* Questions List */}
      {loading ? (
        <div className="space-y-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-44 rounded-xl bg-slate-200 animate-pulse" />
          ))}
        </div>
      ) : questions.length === 0 ? (
        <Card className="p-8 text-center text-sm text-slate-500">
          No PYQs matched your filters. Adjust filters or import additional GATE PDFs.
        </Card>
      ) : (
        <div className="space-y-4">
          {questions.map((q) => {
            const checked = checkResults[q.id];
            const draft = answers[q.id];
            return (
              <Card key={q.id} className="p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="indigo">
                      GATE {q.exam_year} {q.paper_set} • {q.question_number}
                    </Badge>
                    <Badge variant="cyan">{q.question_type}</Badge>
                    <Badge variant="default">+{q.marks} Marks</Badge>
                    <Badge variant="default">
                      {q.subject_name}
                      {q.topic_name ? ` • ${q.topic_name}` : ""}
                    </Badge>
                    {q.user_last_status === "correct" && <Badge variant="emerald">Solved ✓</Badge>}
                    {q.user_last_status === "incorrect" && <Badge variant="rose">Previously Missed</Badge>}
                    {q.needs_review && <Badge variant="amber">Needs Review</Badge>}
                  </div>

                  <div className="flex items-center gap-2">
                    {q.source_reference_url && (
                      <a
                        href={q.source_reference_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs text-slate-500 hover:text-indigo-600 inline-flex items-center gap-1"
                      >
                        <ExternalLink className="w-3.5 h-3.5" /> Official PDF
                      </a>
                    )}
                    <Button variant="ghost" size="sm" onClick={() => handleBookmark(q.id)}>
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
                    {q.image_urls.map((u, idx) => (
                      <div key={idx} className="rounded-lg border border-slate-200 bg-white p-2 max-w-full">
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img
                          src={u.startsWith("http") ? u : `${MEDIA_BASE}${u}`}
                          alt={`Official figure for ${q.question_number}`}
                          className="max-h-72 object-contain"
                        />
                      </div>
                    ))}
                  </div>
                )}

                {q.question_type === "MCQ" && q.options.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {q.options.map((opt) => (
                      <label
                        key={opt.label}
                        className={cn(
                          "flex items-start gap-2.5 rounded-lg border p-3 text-xs cursor-pointer transition-colors",
                          draft === opt.label
                            ? "border-indigo-500 bg-indigo-50"
                            : "border-slate-200 bg-slate-50/70 hover:border-slate-300"
                        )}
                      >
                        <input
                          type="radio"
                          name={`pyq-${q.id}`}
                          checked={draft === opt.label}
                          onChange={() => setAnswers((p) => ({ ...p, [q.id]: opt.label }))}
                          className="mt-0.5 accent-indigo-600"
                        />
                        <span className="font-mono font-semibold text-slate-500">({opt.label})</span>
                        <MathText text={opt.text} className="text-slate-800 flex-1" />
                      </label>
                    ))}
                  </div>
                )}

                {q.question_type === "MSQ" && q.options.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {q.options.map((opt) => {
                      const arr = Array.isArray(draft) ? (draft as string[]) : [];
                      const selected = arr.includes(opt.label);
                      return (
                        <label
                          key={opt.label}
                          className={cn(
                            "flex items-start gap-2.5 rounded-lg border p-3 text-xs cursor-pointer transition-colors",
                            selected
                              ? "border-indigo-500 bg-indigo-50"
                              : "border-slate-200 bg-slate-50/70 hover:border-slate-300"
                          )}
                        >
                          <input
                            type="checkbox"
                            checked={selected}
                            onChange={() => {
                              const next = selected
                                ? arr.filter((x) => x !== opt.label)
                                : [...arr, opt.label].sort();
                              setAnswers((p) => ({ ...p, [q.id]: next }));
                            }}
                            className="mt-0.5 accent-indigo-600"
                          />
                          <span className="font-mono font-semibold text-slate-500">({opt.label})</span>
                          <MathText text={opt.text} className="text-slate-800 flex-1" />
                        </label>
                      );
                    })}
                  </div>
                )}

                {q.question_type === "NAT" && (
                  <div className="max-w-xs">
                    <Input
                      placeholder="Enter numerical answer..."
                      value={draft !== undefined && draft !== null ? String(draft) : ""}
                      onChange={(e) => setAnswers((p) => ({ ...p, [q.id]: e.target.value }))}
                      className="font-mono"
                    />
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                  <Button variant="secondary" size="sm" onClick={() => handleCheck(q)}>
                    Check Answer
                  </Button>
                </div>

                {checked && (
                  <div
                    className={cn(
                      "rounded-lg border p-3.5 text-xs space-y-2",
                      checked.is_correct
                        ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                        : "border-rose-200 bg-rose-50 text-rose-900"
                    )}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold flex items-center gap-1.5">
                        {checked.is_correct ? (
                          <>
                            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                            Correct (+{checked.marks_awarded} marks)
                          </>
                        ) : (
                          <>
                            <XCircle className="w-4 h-4 text-rose-600" />
                            Incorrect ({checked.marks_awarded} marks) — Added to Mistake Notebook
                          </>
                        )}
                      </span>
                      <span className="font-mono font-semibold">
                        Official Key: {formatAnswerDisplay(checked.correct_answer)}
                      </span>
                    </div>
                    {checked.explanation && (
                      <div className="text-slate-700 pt-1 border-t border-slate-200/70">
                        <MathText text={checked.explanation} />
                      </div>
                    )}
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      )}

      {/* Custom Test Builder Modal */}
      {showCustomModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
          <Card className="max-w-lg w-full bg-white border-slate-200 shadow-xl">
            <CardHeader>
              <CardTitle>Generate Custom PYQ Practice Test</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleCreateCustomTest} className="space-y-4">
                <div className="space-y-1.5">
                  <label className="text-xs text-slate-600">Test Title</label>
                  <Input
                    value={customTitle}
                    onChange={(e) => setCustomTitle(e.target.value)}
                    required
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1.5">
                    <label className="text-xs text-slate-600">Max Questions</label>
                    <Input
                      type="number"
                      min={1}
                      max={65}
                      value={customLimit}
                      onChange={(e) => setCustomLimit(Number(e.target.value))}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-xs text-slate-600">Duration (Minutes)</label>
                    <Input
                      type="number"
                      min={5}
                      max={180}
                      value={customDuration}
                      onChange={(e) => setCustomDuration(Number(e.target.value))}
                    />
                  </div>
                </div>
                <div className="space-y-2 text-xs text-slate-700">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={onlyUnattempted}
                      onChange={(e) => setOnlyUnattempted(e.target.checked)}
                      className="accent-indigo-600"
                    />
                    Only previously unattempted questions
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={onlyWeakTopics}
                      onChange={(e) => setOnlyWeakTopics(e.target.checked)}
                      className="accent-indigo-600"
                    />
                    Prioritize weak topics from Mistake Notebook
                  </label>
                  <p className="text-[11px] text-slate-500">
                    Uses your currently active Subject, Topic, Year, Type, and Marks filters. Duplicate questions are automatically prevented.
                  </p>
                </div>
                <div className="flex justify-end gap-2 pt-2">
                  <Button type="button" variant="ghost" onClick={() => setShowCustomModal(false)}>
                    Cancel
                  </Button>
                  <Button type="submit" variant="primary" disabled={creatingTest}>
                    <Play className="w-3.5 h-3.5" />
                    {creatingTest ? "Generating..." : "Start Custom Test"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}

function PYQPracticeWithParams() {
  const searchParams = useSearchParams();
  const subjectParam = searchParams.get("subject_id") || "";
  return <PYQPracticeContent key={subjectParam || "all"} initialSubject={subjectParam} />;
}

export default function PYQPracticePage() {
  return (
    <React.Suspense fallback={<div className="h-96 rounded-xl bg-slate-200 animate-pulse" />}>
      <PYQPracticeWithParams />
    </React.Suspense>
  );
}
