"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  Bookmark,
  BookmarkCheck,
  ChevronLeft,
  ChevronRight,
  Clock,
  Eraser,
  Flag,
  Send,
} from "lucide-react";
import { api, MEDIA_BASE } from "@/lib/api";
import { AttemptQuestionItem, PaletteStatus, TestAttemptSession } from "@/lib/types";
import { cn, formatTimerClock } from "@/lib/utils";
import { MathText } from "@/components/math/MathText";
import { Badge, Button, Card, Input } from "@/components/ui/primitives";

const PALETTE_STYLE: Record<PaletteStatus, string> = {
  not_visited: "bg-slate-100 text-slate-600 border-slate-300",
  not_answered: "bg-rose-500 text-white border-rose-600",
  answered: "bg-emerald-600 text-white border-emerald-700",
  marked_for_review: "bg-purple-600 text-white border-purple-700",
  answered_and_marked: "bg-purple-600 text-white border-emerald-500 ring-2 ring-emerald-500/50",
};

export function ExamInterface({ initialSession }: { initialSession: TestAttemptSession }) {
  const router = useRouter();
  const [items, setItems] = useState<AttemptQuestionItem[]>(initialSession.questions);
  const [activeIdx, setActiveIdx] = useState(0);
  const [activeSection, setActiveSection] = useState<string>("ALL");
  const [elapsedSeconds, setElapsedSeconds] = useState(initialSession.time_consumed_seconds || 0);
  const [submitting, setSubmitting] = useState(false);
  const [showConfirmModal, setShowConfirmModal] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string>("Synced");

  const questionStartTimeRef = useRef<number>(Date.now());
  const totalDurationSeconds = initialSession.duration_minutes * 60;
  const remainingSeconds = Math.max(0, totalDurationSeconds - elapsedSeconds);

  const sections = useMemo(() => {
    const unique = Array.from(new Set(items.map((i) => i.section_name)));
    return unique.length > 1 ? ["ALL", ...unique] : unique;
  }, [items]);

  const visibleIndices = useMemo(() => {
    if (activeSection === "ALL") return items.map((_, i) => i);
    return items.map((it, i) => (it.section_name === activeSection ? i : -1)).filter((i) => i >= 0);
  }, [items, activeSection]);

  const currentItem = items[activeIdx];

  // Countdown timer
  useEffect(() => {
    if (initialSession.status === "submitted") return;
    const id = setInterval(() => {
      setElapsedSeconds((prev) => {
        const next = prev + 1;
        if (next >= totalDurationSeconds) {
          clearInterval(id);
          void handleSubmit(next);
        }
        return next;
      });
    }, 1000);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialSession.attempt_id]);

  // Mark visited on open
  useEffect(() => {
    questionStartTimeRef.current = Date.now();
    if (currentItem && currentItem.palette_status === "not_visited") {
      void persistResponse(activeIdx, currentItem.submitted_answer, "not_answered", false, 0);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeIdx]);

  const hasAnswer = (ans: unknown) => {
    if (ans === null || ans === undefined) return false;
    if (typeof ans === "string") return ans.trim().length > 0;
    if (Array.isArray(ans)) return ans.length > 0;
    return true;
  };

  const persistResponse = async (
    idx: number,
    answer: unknown,
    status: PaletteStatus,
    marked: boolean,
    deltaOverride?: number
  ) => {
    const target = items[idx];
    if (!target) return;
    const delta =
      deltaOverride !== undefined
        ? deltaOverride
        : Math.max(1, Math.round((Date.now() - questionStartTimeRef.current) / 1000));
    questionStartTimeRef.current = Date.now();

    setItems((prev) =>
      prev.map((it, i) =>
        i === idx
          ? {
              ...it,
              submitted_answer: answer,
              palette_status: status,
              is_marked_for_review: marked,
              time_spent_seconds: it.time_spent_seconds + delta,
            }
          : it
      )
    );

    setSaveMessage("Saving...");
    try {
      await api.patch(`/tests/attempts/${initialSession.attempt_id}/response`, {
        question_id: target.question.id,
        submitted_answer: answer ?? null,
        palette_status: status,
        is_marked_for_review: marked,
        time_spent_delta_seconds: delta,
      });
      setSaveMessage("Saved");
    } catch {
      setSaveMessage("Save retry needed");
    }
  };

  const setDraftAnswer = (answer: unknown) => {
    setItems((prev) =>
      prev.map((it, i) => (i === activeIdx ? { ...it, submitted_answer: answer } : it))
    );
  };

  const handleSaveAndNext = async () => {
    const ans = currentItem.submitted_answer;
    const status: PaletteStatus = hasAnswer(ans) ? "answered" : "not_answered";
    await persistResponse(activeIdx, ans, status, false);
    if (activeIdx < items.length - 1) setActiveIdx(activeIdx + 1);
  };

  const handleMarkForReviewAndNext = async () => {
    const ans = currentItem.submitted_answer;
    const status: PaletteStatus = hasAnswer(ans) ? "answered_and_marked" : "marked_for_review";
    await persistResponse(activeIdx, ans, status, true);
    if (activeIdx < items.length - 1) setActiveIdx(activeIdx + 1);
  };

  const handleClearResponse = async () => {
    await persistResponse(activeIdx, null, "not_answered", false, 0);
  };

  const handleToggleBookmark = async () => {
    const qid = currentItem.question.id;
    const res = await api.post<{ is_bookmarked: boolean }>(`/pyqs/${qid}/bookmark`);
    setItems((prev) =>
      prev.map((it, i) =>
        i === activeIdx
          ? { ...it, question: { ...it.question, is_bookmarked: res.is_bookmarked } }
          : it
      )
    );
  };

  const handleSubmit = async (finalElapsed?: number) => {
    if (submitting) return;
    setSubmitting(true);
    try {
      // Save current draft before submitting
      if (currentItem) {
        const st: PaletteStatus = hasAnswer(currentItem.submitted_answer)
          ? currentItem.is_marked_for_review
            ? "answered_and_marked"
            : "answered"
          : currentItem.is_marked_for_review
          ? "marked_for_review"
          : "not_answered";
        await persistResponse(activeIdx, currentItem.submitted_answer, st, currentItem.is_marked_for_review);
      }
      await api.post(`/tests/attempts/${initialSession.attempt_id}/submit`, {
        time_consumed_seconds: finalElapsed ?? elapsedSeconds,
      });
      router.push(`/test/result/${initialSession.attempt_id}`);
    } catch {
      setSubmitting(false);
    }
  };

  const counts = useMemo(() => {
    const c = { answered: 0, not_answered: 0, marked: 0, not_visited: 0 };
    for (const it of items) {
      if (it.palette_status === "answered") c.answered++;
      else if (it.palette_status === "not_answered") c.not_answered++;
      else if (it.palette_status === "marked_for_review" || it.palette_status === "answered_and_marked") c.marked++;
      else c.not_visited++;
    }
    return c;
  }, [items]);

  if (!currentItem) return null;
  const q = currentItem.question;

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      {/* Top Examination Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-md px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-xs font-mono font-semibold uppercase tracking-wider text-indigo-600">
              GATE CBT Console
            </span>
            <span className="text-xs text-slate-400">•</span>
            <span className="text-xs text-slate-500">Attempt #{initialSession.attempt_number}</span>
            <span className="text-xs text-slate-400">•</span>
            <span className="text-[11px] font-medium text-emerald-600">{saveMessage}</span>
          </div>
          <h1 className="text-sm sm:text-base font-semibold truncate text-slate-900">{initialSession.test_title}</h1>
        </div>

        <div className="flex items-center gap-3 shrink-0">
          <div
            className={cn(
              "flex items-center gap-2 px-3 py-1.5 rounded-lg border font-mono text-sm font-semibold",
              remainingSeconds < 300
                ? "border-rose-300 bg-rose-50 text-rose-700 animate-pulse"
                : "border-slate-200 bg-slate-50 text-slate-900"
            )}
          >
            <Clock className="w-4 h-4 text-indigo-600" />
            <span>{formatTimerClock(remainingSeconds)}</span>
          </div>
          <Button variant="primary" size="sm" onClick={() => setShowConfirmModal(true)}>
            <Send className="w-3.5 h-3.5" />
            Submit Test
          </Button>
        </div>
      </header>

      {/* Section Tabs */}
      {sections.length > 1 && (
        <div className="border-b border-slate-200 bg-white px-6 py-2 flex items-center gap-2 overflow-x-auto">
          {sections.map((sec) => (
            <button
              key={sec}
              onClick={() => {
                setActiveSection(sec);
                const firstIdx =
                  sec === "ALL" ? 0 : items.findIndex((it) => it.section_name === sec);
                if (firstIdx >= 0) setActiveIdx(firstIdx);
              }}
              className={cn(
                "px-3 py-1 rounded-md text-xs font-medium transition-colors cursor-pointer",
                activeSection === sec
                  ? "bg-indigo-600 text-white"
                  : "bg-slate-100 text-slate-600 hover:text-slate-900"
              )}
            >
              {sec === "ALL" ? `All Sections (${items.length})` : sec}
            </button>
          ))}
        </div>
      )}

      {/* Main Split Exam Workspace */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-0">
        {/* Left: Question Panel */}
        <div className="lg:col-span-9 p-4 sm:p-6 flex flex-col justify-between border-r border-slate-200 bg-slate-50">
          <div className="space-y-5 max-w-4xl">
            {/* Question Meta Header */}
            <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-200">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-semibold text-slate-900">
                  Question {currentItem.order} of {items.length}
                </span>
                <Badge variant="indigo">{q.question_type}</Badge>
                <Badge variant="cyan">
                  +{q.marks} {q.question_type === "MCQ" ? `/ -${(q.marks / 3).toFixed(2)}` : "/ 0"} Marks
                </Badge>
                <Badge variant="default">
                  GATE {q.exam_year} {q.paper_set} • {q.question_number}
                </Badge>
                <Badge variant="default">{q.subject_name}</Badge>
              </div>

              <Button variant="ghost" size="sm" onClick={handleToggleBookmark}>
                {q.is_bookmarked ? (
                  <>
                    <BookmarkCheck className="w-4 h-4 text-amber-500" />
                    <span className="text-amber-700">Bookmarked</span>
                  </>
                ) : (
                  <>
                    <Bookmark className="w-4 h-4" />
                    <span>Bookmark</span>
                  </>
                )}
              </Button>
            </div>

            {/* Question Body */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4 shadow-2xs">
              <MathText text={q.question_text} className="text-base text-slate-900" />

              {q.image_urls && q.image_urls.length > 0 && (
                <div className="space-y-3 pt-2">
                  {q.image_urls.map((url, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg border border-slate-200 bg-white p-2 inline-block max-w-full"
                    >
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={url.startsWith("http") ? url : `${MEDIA_BASE}${url}`}
                        alt={`Official figure for ${q.question_number}`}
                        className="max-h-96 object-contain"
                      />
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Answer Inputs by Type */}
            <div className="space-y-2.5">
              {q.question_type === "MCQ" && (
                <div className="space-y-2.5">
                  {q.options.map((opt) => {
                    const selected = currentItem.submitted_answer === opt.label;
                    return (
                      <label
                        key={opt.label}
                        className={cn(
                          "flex items-start gap-3 rounded-xl border p-3.5 cursor-pointer transition-all bg-white",
                          selected
                            ? "border-indigo-500 bg-indigo-50/70 ring-1 ring-indigo-500/30"
                            : "border-slate-200 hover:border-slate-300"
                        )}
                      >
                        <input
                          type="radio"
                          name={`q-${q.id}`}
                          checked={selected}
                          onChange={() => setDraftAnswer(opt.label)}
                          className="mt-1 accent-indigo-600"
                        />
                        <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
                          {opt.label}
                        </span>
                        <div className="flex-1 text-sm text-slate-800">
                          <MathText text={opt.text} />
                        </div>
                      </label>
                    );
                  })}
                </div>
              )}

              {q.question_type === "MSQ" && (
                <div className="space-y-2.5">
                  <p className="text-xs text-amber-700 font-medium">
                    Multiple Select Question (MSQ): Select ALL correct options. No partial or negative marking.
                  </p>
                  {q.options.map((opt) => {
                    const arr = Array.isArray(currentItem.submitted_answer)
                      ? (currentItem.submitted_answer as string[])
                      : [];
                    const selected = arr.includes(opt.label);
                    return (
                      <label
                        key={opt.label}
                        className={cn(
                          "flex items-start gap-3 rounded-xl border p-3.5 cursor-pointer transition-all bg-white",
                          selected
                            ? "border-indigo-500 bg-indigo-50/70 ring-1 ring-indigo-500/30"
                            : "border-slate-200 hover:border-slate-300"
                        )}
                      >
                        <input
                          type="checkbox"
                          checked={selected}
                          onChange={() => {
                            const next = selected
                              ? arr.filter((x) => x !== opt.label)
                              : [...arr, opt.label].sort();
                            setDraftAnswer(next);
                          }}
                          className="mt-1 accent-indigo-600"
                        />
                        <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
                          {opt.label}
                        </span>
                        <div className="flex-1 text-sm text-slate-800">
                          <MathText text={opt.text} />
                        </div>
                      </label>
                    );
                  })}
                </div>
              )}

              {q.question_type === "NAT" && (
                <Card className="p-4 max-w-sm space-y-3 bg-white">
                  <div className="text-xs font-medium text-slate-700">
                    Numerical Answer Type (NAT) — Enter exact value
                  </div>
                  <Input
                    type="text"
                    inputMode="decimal"
                    placeholder="Enter numerical answer..."
                    value={
                      currentItem.submitted_answer !== null &&
                      currentItem.submitted_answer !== undefined
                        ? String(currentItem.submitted_answer)
                        : ""
                    }
                    onChange={(e) => setDraftAnswer(e.target.value)}
                    className="font-mono text-base"
                  />
                  <div className="grid grid-cols-3 gap-1.5">
                    {["7", "8", "9", "4", "5", "6", "1", "2", "3", "-", "0", "."].map((key) => (
                      <button
                        key={key}
                        type="button"
                        onClick={() => {
                          const cur = String(currentItem.submitted_answer ?? "");
                          setDraftAnswer(cur + key);
                        }}
                        className="h-9 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 font-mono text-sm text-slate-800 cursor-pointer"
                      >
                        {key}
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => {
                        const cur = String(currentItem.submitted_answer ?? "");
                        setDraftAnswer(cur.slice(0, -1));
                      }}
                      className="col-span-3 h-8 rounded-lg border border-slate-200 bg-slate-100 hover:bg-slate-200 text-xs text-slate-700 cursor-pointer"
                    >
                      Backspace
                    </button>
                  </div>
                </Card>
              )}
            </div>
          </div>

          {/* Bottom Navigation Bar */}
          <div className="pt-6 mt-6 border-t border-slate-200 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={activeIdx === 0}
                onClick={() => setActiveIdx((i) => Math.max(0, i - 1))}
              >
                <ChevronLeft className="w-4 h-4" />
                Previous
              </Button>
              <Button variant="ghost" size="sm" onClick={handleClearResponse}>
                <Eraser className="w-3.5 h-3.5" />
                Clear Response
              </Button>
              <Button variant="secondary" size="sm" onClick={handleMarkForReviewAndNext}>
                <Flag className="w-3.5 h-3.5 text-purple-600" />
                Mark for Review & Next
              </Button>
            </div>

            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={activeIdx === items.length - 1}
                onClick={() => setActiveIdx((i) => Math.min(items.length - 1, i + 1))}
              >
                Next
                <ChevronRight className="w-4 h-4" />
              </Button>
              <Button variant="success" size="md" onClick={handleSaveAndNext}>
                Save & Next
              </Button>
            </div>
          </div>
        </div>

        {/* Right: Question Palette */}
        <aside className="lg:col-span-3 bg-white p-4 sm:p-5 space-y-5">
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
              Question Palette
            </h2>
            <div className="grid grid-cols-2 gap-2 text-[11px] text-slate-700">
              <div className="flex items-center gap-2">
                <span className="h-4 w-4 rounded bg-emerald-600 inline-block" />
                <span>Answered ({counts.answered})</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="h-4 w-4 rounded bg-rose-500 inline-block" />
                <span>Not Answered ({counts.not_answered})</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="h-4 w-4 rounded bg-purple-600 inline-block" />
                <span>Marked ({counts.marked})</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="h-4 w-4 rounded bg-slate-100 border border-slate-300 inline-block" />
                <span>Not Visited ({counts.not_visited})</span>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-5 gap-2 max-h-[60vh] overflow-y-auto pr-1">
            {visibleIndices.map((idx) => {
              const it = items[idx];
              return (
                <button
                  key={it.question.id}
                  onClick={() => setActiveIdx(idx)}
                  className={cn(
                    "h-9 rounded-lg border text-xs font-mono font-semibold transition-all cursor-pointer",
                    PALETTE_STYLE[it.palette_status],
                    activeIdx === idx && "ring-2 ring-indigo-600 scale-105"
                  )}
                >
                  {it.order}
                </button>
              );
            })}
          </div>
        </aside>
      </div>

      {/* Confirmation Modal */}
      {showConfirmModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
          <Card className="max-w-md w-full p-6 space-y-4 bg-white border-slate-200 shadow-xl">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-amber-50 text-amber-600 border border-amber-200">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-slate-900">Submit Examination?</h3>
                <p className="text-xs text-slate-500">
                  Once submitted, your answers will be evaluated using official GATE marking rules.
                </p>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                <div className="text-lg font-mono font-bold text-emerald-600">{counts.answered}</div>
                <div className="text-[11px] text-slate-500">Answered</div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                <div className="text-lg font-mono font-bold text-purple-600">{counts.marked}</div>
                <div className="text-[11px] text-slate-500">Marked</div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                <div className="text-lg font-mono font-bold text-slate-600">
                  {counts.not_answered + counts.not_visited}
                </div>
                <div className="text-[11px] text-slate-500">Unattempted</div>
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="ghost" onClick={() => setShowConfirmModal(false)}>
                Resume Test
              </Button>
              <Button variant="primary" onClick={() => handleSubmit()} disabled={submitting}>
                {submitting ? "Evaluating..." : "Confirm & Submit"}
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
