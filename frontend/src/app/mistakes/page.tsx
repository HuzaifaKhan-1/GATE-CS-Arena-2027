"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { CalendarCheck2, CheckCircle2, NotebookPen, Play, Save } from "lucide-react";
import { api } from "@/lib/api";
import {
  MistakeEntry,
  RevisionScheduleItem,
  Subject,
  SyllabusSummary,
  TestSummary,
} from "@/lib/types";
import { formatAnswerDisplay } from "@/lib/utils";
import { MathText } from "@/components/math/MathText";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, Select } from "@/components/ui/primitives";

export default function MistakeNotebookPage() {
  const router = useRouter();
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [mistakes, setMistakes] = useState<MistakeEntry[]>([]);
  const [revisions, setRevisions] = useState<RevisionScheduleItem[]>([]);
  const [subjectId, setSubjectId] = useState("");
  const [topicId, setTopicId] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [noteDrafts, setNoteDrafts] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (subjectId) params.set("subject_id", subjectId);
    if (topicId) params.set("topic_id", topicId);
    if (statusFilter) params.set("revision_status", statusFilter);

    try {
      const [syl, mks, revs] = await Promise.all([
        api.get<SyllabusSummary>("/syllabus"),
        api.get<MistakeEntry[]>(`/mistakes?${params.toString()}`),
        api.get<RevisionScheduleItem[]>("/mistakes/schedule"),
      ]);
      setSubjects(syl.subjects);
      setMistakes(mks);
      setRevisions(revs);
      const drafts: Record<string, string> = {};
      mks.forEach((m) => {
        drafts[m.id] = m.personal_note || "";
      });
      setNoteDrafts(drafts);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [subjectId, topicId, statusFilter]);

  const selectedSubject = subjects.find((s) => String(s.id) === subjectId);

  const updateMistake = async (id: string, patch: { revision_status?: string; personal_note?: string }) => {
    await api.patch(`/mistakes/${id}`, patch);
    await loadData();
  };

  const handleReattemptMistakes = async () => {
    setError(null);
    try {
      const q = subjectId ? `?subject_id=${subjectId}` : "";
      const test = await api.post<TestSummary>(`/mistakes/reattempt-test${q}`);
      const session = await api.post<{ attempt_id: string }>(`/tests/${test.id}/start`);
      router.push(`/test/${session.attempt_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No unmastered mistakes to practice.");
    }
  };

  const completeRevision = async (id: string) => {
    await api.patch(`/mistakes/schedule/${id}/complete`);
    setRevisions((prev) => prev.map((r) => (r.id === id ? { ...r, completed: true } : r)));
  };

  const masteredCount = mistakes.filter((m) => m.revision_status === "mastered").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Mistake Notebook & Revision Queue</h1>
          <p className="text-sm text-slate-500 mt-1">
            Incorrect test and practice questions are automatically logged here. Track repeated errors, add notes, and master weak concepts.
          </p>
        </div>

        <Button variant="primary" size="md" onClick={handleReattemptMistakes}>
          <Play className="w-4 h-4" />
          Reattempt Unmastered Mistakes
        </Button>
      </div>

      {error && (
        <div className="p-3 rounded-xl border border-rose-200 bg-rose-50 text-xs text-rose-700">
          {error}
        </div>
      )}

      {/* Summary & Filters */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
        <Card className="p-4 flex items-center justify-between">
          <div>
            <div className="text-xs text-slate-500">Logged Mistakes</div>
            <div className="text-2xl font-mono font-bold text-slate-900 mt-0.5">{mistakes.length}</div>
          </div>
          <Badge variant="emerald">{masteredCount} mastered</Badge>
        </Card>

        <Select
          value={subjectId}
          onChange={(e) => {
            setSubjectId(e.target.value);
            setTopicId("");
          }}
        >
          <option value="">All Subjects</option>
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

        <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Revision Statuses</option>
          <option value="needs_revision">Needs Revision</option>
          <option value="reviewing">Reviewing</option>
          <option value="mastered">Mastered</option>
        </Select>
      </div>

      {/* Scheduled Revisions */}
      {revisions.some((r) => !r.completed) && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <CalendarCheck2 className="w-4 h-4 text-cyan-600" />
              Pending Spaced Revisions (2-Day & 7-Day Reminders)
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {revisions
              .filter((r) => !r.completed)
              .map((r) => (
                <div
                  key={r.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs"
                >
                  <div className="min-w-0">
                    <div className="font-medium text-slate-800">
                      {r.subject_name} • GATE {r.exam_year} {r.question_number} ({r.interval_days}-day interval)
                    </div>
                    <div className="text-slate-500 truncate mt-0.5">{r.question_text}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-slate-500">
                      Due {new Date(r.scheduled_for).toLocaleDateString()}
                    </span>
                    <Button variant="success" size="sm" onClick={() => completeRevision(r.id)}>
                      <CheckCircle2 className="w-3.5 h-3.5" /> Done
                    </Button>
                  </div>
                </div>
              ))}
          </CardContent>
        </Card>
      )}

      {/* Mistakes List */}
      {loading ? (
        <div className="h-64 rounded-xl bg-slate-200 animate-pulse" />
      ) : mistakes.length === 0 ? (
        <Card className="p-10 text-center space-y-2">
          <NotebookPen className="w-8 h-8 text-slate-400 mx-auto" />
          <p className="text-sm text-slate-700">Your Mistake Notebook is clean for these filters.</p>
          <p className="text-xs text-slate-500">
            Attempt Subject Tests, PYQ Practice, or Full Mocks — any wrong answers are automatically recorded here.
          </p>
        </Card>
      ) : (
        <div className="space-y-4">
          {mistakes.map((m) => (
            <Card key={m.id} className="p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="indigo">
                    GATE {m.question.exam_year} {m.question.paper_set} • {m.question.question_number}
                  </Badge>
                  <Badge variant="default">
                    {m.question.subject_name}
                    {m.question.topic_name ? ` • ${m.question.topic_name}` : ""}
                  </Badge>
                  <Badge variant="rose">{m.failed_attempts}x failed</Badge>
                  <Badge
                    variant={
                      m.revision_status === "mastered"
                        ? "emerald"
                        : m.revision_status === "reviewing"
                        ? "amber"
                        : "rose"
                    }
                  >
                    {m.revision_status.replace("_", " ")}
                  </Badge>
                </div>

                <div className="flex gap-1.5">
                  <Button
                    variant={m.revision_status === "mastered" ? "outline" : "success"}
                    size="sm"
                    onClick={() =>
                      updateMistake(m.id, {
                        revision_status:
                          m.revision_status === "mastered" ? "needs_revision" : "mastered",
                      })
                    }
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    {m.revision_status === "mastered" ? "Reopen" : "Mark Mastered"}
                  </Button>
                </div>
              </div>

              <MathText text={m.question.question_text} className="text-sm text-slate-900" />

              <div className="flex flex-wrap gap-6 text-xs pt-2 border-t border-slate-200">
                <div>
                  <span className="text-slate-500">Last Wrong Answer: </span>
                  <span className="font-mono font-semibold text-rose-600">
                    {formatAnswerDisplay(m.last_wrong_answer)}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500">Official Answer: </span>
                  <span className="font-mono font-semibold text-emerald-700">
                    {formatAnswerDisplay(m.question.correct_answer)}
                  </span>
                </div>
                <div className="text-slate-500">
                  Last attempted {new Date(m.last_attempted_at).toLocaleDateString()}
                </div>
              </div>

              <div className="flex gap-2">
                <Input
                  placeholder="Write what concept you missed or trap to watch out for..."
                  value={noteDrafts[m.id] ?? ""}
                  onChange={(e) => setNoteDrafts((p) => ({ ...p, [m.id]: e.target.value }))}
                />
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => updateMistake(m.id, { personal_note: noteDrafts[m.id] ?? "" })}
                >
                  <Save className="w-3.5 h-3.5" /> Save Note
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
