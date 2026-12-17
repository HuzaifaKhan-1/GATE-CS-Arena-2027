"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, Cpu, Play, Sparkles, Timer } from "lucide-react";
import { api } from "@/lib/api";
import { Subject, SyllabusSummary } from "@/lib/types";
import { formatDurationHMS } from "@/lib/utils";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Select } from "@/components/ui/primitives";

interface MockOverview {
  available_papers: Array<{
    exam_year: number;
    paper_set: string;
    question_count: number;
    is_complete_65: boolean;
  }>;
  mock_tests: Array<{
    id: string;
    title: string;
    test_type: string;
    total_questions: number;
    total_marks: number;
    duration_minutes: number;
    warning?: string | null;
    created_at: string;
  }>;
  history: Array<{
    id: string;
    attempt_id: string;
    mock_mode: string;
    exam_year?: number | null;
    score: number;
    max_score: number;
    accuracy_percentage: number;
    ga_score: number;
    tech_score: number;
    time_consumed_seconds: number;
    completed_at: string;
  }>;
}

export default function FullLengthMocksPage() {
  const router = useRouter();
  const [overview, setOverview] = useState<MockOverview | null>(null);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [mode, setMode] = useState<string>("full_mock_pyq_year");
  const [selectedPaper, setSelectedPaper] = useState<string>("2026:CS1");
  const [weights, setWeights] = useState<Record<number, number>>({});
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      api.get<MockOverview>("/mocks/overview"),
      api.get<SyllabusSummary>("/syllabus"),
    ]).then(([ov, syl]) => {
      setOverview(ov);
      setSubjects(syl.subjects.filter((s) => !s.is_general_aptitude));
      const initW: Record<number, number> = {};
      syl.subjects
        .filter((s) => !s.is_general_aptitude)
        .forEach((s) => {
          initW[s.id] = s.default_mock_weight;
        });
      setWeights(initW);
      if (ov.available_papers.length > 0) {
        setSelectedPaper(`${ov.available_papers[0].exam_year}:${ov.available_papers[0].paper_set}`);
      }
    });
  }, []);

  const handleGenerateAndLaunch = async () => {
    setGenerating(true);
    setError(null);
    try {
      const [yrStr, pSet] = selectedPaper.split(":");
      const res = await api.post<{ id: string; warning?: string | null }>("/mocks/generate", {
        mode,
        exam_year: mode === "full_mock_pyq_year" ? Number(yrStr) : undefined,
        paper_set: mode === "full_mock_pyq_year" ? pSet : "CS",
        subject_weights: mode === "full_mock_weighted" ? weights : undefined,
        prefer_unseen: true,
      });
      const session = await api.post<{ attempt_id: string }>(`/tests/${res.id}/start`);
      router.push(`/test/${session.attempt_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate mock test");
      setGenerating(false);
    }
  };

  const launchExistingMock = async (testId: string) => {
    const session = await api.post<{ attempt_id: string }>(`/tests/${testId}/start?force_new=true`);
    router.push(`/test/${session.attempt_id}`);
  };

  if (!overview) {
    return <div className="h-96 rounded-xl bg-slate-200 animate-pulse" />;
  }

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2 mb-1">
          <Badge variant="indigo">65 Questions • 100 Marks • 180 Minutes</Badge>
          <Badge variant="cyan">100% Official PYQ-Based Practice Mocks</Badge>
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Full-Length GATE CS Mock Tests</h1>
        <p className="text-sm text-slate-500 mt-1">
          All mocks are PYQ-based practice exams (GA: 10 Qs / 15 marks + Technical: 55 Qs / 85 marks) assembled strictly from verified GATE previous-year questions without fabricating missing slots.
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-xl border border-rose-200 bg-rose-50 text-xs text-rose-700">
          {error}
        </div>
      )}

      {/* Mock Mode Selector */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Cpu className="w-4 h-4 text-indigo-600" />
            Configure New PYQ-Based GATE Mock
          </CardTitle>
          <CardDescription>
            Choose from 5 simulation modes. Unseen questions are prioritized automatically.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-5 gap-2.5">
            {[
              { id: "full_mock_pyq_year", title: "Previous-Year Paper", desc: "Exact official year set" },
              { id: "full_mock_mixed", title: "PYQ Mixed Mock", desc: "Balanced across years" },
              { id: "full_mock_weighted", title: "Subject-Weighted", desc: "Custom subject weights" },
              { id: "full_mock_weak", title: "Weak-Area Mock", desc: "Targets Mistake Notebook" },
              { id: "full_mock_timed", title: "Timed Unseen Mock", desc: "Strictly unseen PYQs" },
            ].map((m) => (
              <button
                key={m.id}
                onClick={() => setMode(m.id)}
                className={`text-left rounded-xl border p-3 transition-all cursor-pointer ${
                  mode === m.id
                    ? "border-indigo-500 bg-indigo-50"
                    : "border-slate-200 bg-slate-50/70 hover:border-slate-300"
                }`}
              >
                <div className="text-xs font-semibold text-slate-900">{m.title}</div>
                <div className="text-[11px] text-slate-500 mt-0.5">{m.desc}</div>
              </button>
            ))}
          </div>

          {mode === "full_mock_pyq_year" && (
            <div className="max-w-md space-y-1.5">
              <label className="text-xs text-slate-600">Select Official GATE CS Paper</label>
              <Select value={selectedPaper} onChange={(e) => setSelectedPaper(e.target.value)}>
                {overview.available_papers.map((p) => (
                  <option key={`${p.exam_year}:${p.paper_set}`} value={`${p.exam_year}:${p.paper_set}`}>
                    GATE {p.exam_year} ({p.paper_set}) — {p.question_count}/65 verified PYQs
                    {p.is_complete_65 ? " [Complete Paper]" : " [Partial]"}
                  </option>
                ))}
              </Select>
            </div>
          )}

          {mode === "full_mock_weighted" && (
            <div className="space-y-2">
              <div className="text-xs text-slate-600">
                Configurable Subject Weightage (relative weights based on historical GATE patterns):
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
                {subjects.map((s) => (
                  <div key={s.id} className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 space-y-1">
                    <div className="text-[11px] text-slate-700 truncate">{s.short_name}</div>
                    <Input
                      type="number"
                      min={0}
                      max={30}
                      value={weights[s.id] ?? s.default_mock_weight}
                      onChange={(e) =>
                        setWeights((prev) => ({ ...prev, [s.id]: Number(e.target.value) }))
                      }
                      className="h-7 text-xs font-mono"
                    />
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-4 pt-2 border-t border-slate-200">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Sparkles className="w-4 h-4 text-cyan-600" />
              <span>Official GATE negative marking (+1/-0.33, +2/-0.67, MSQ/NAT 0 neg) applied.</span>
            </div>
            <Button variant="primary" size="lg" onClick={handleGenerateAndLaunch} disabled={generating}>
              <Play className="w-4 h-4" />
              {generating ? "Assembling Mock..." : "Generate & Start GATE Mock"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Mock Test History */}
      <Card>
        <CardHeader>
          <CardTitle>Mock Test History</CardTitle>
          <CardDescription>Complete attempt archive — scores are never overwritten.</CardDescription>
        </CardHeader>
        <CardContent>
          {overview.history.length === 0 ? (
            <div className="text-xs text-slate-500 py-6 text-center">
              No completed full-length mocks yet. Launch your first mock above!
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="py-2.5 pr-4">Date</th>
                    <th className="py-2.5 pr-4">Mode</th>
                    <th className="py-2.5 pr-4">Score</th>
                    <th className="py-2.5 pr-4">GA / Tech</th>
                    <th className="py-2.5 pr-4">Accuracy</th>
                    <th className="py-2.5 pr-4">Time</th>
                    <th className="py-2.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {overview.history.map((h) => (
                    <tr key={h.id}>
                      <td className="py-3 pr-4 text-slate-700">
                        {new Date(h.completed_at).toLocaleDateString()}
                      </td>
                      <td className="py-3 pr-4">
                        <Badge variant="indigo">
                          {h.mock_mode.replace("full_mock_", "")}
                          {h.exam_year ? ` (${h.exam_year})` : ""}
                        </Badge>
                      </td>
                      <td className="py-3 pr-4 font-mono font-semibold text-indigo-600">
                        {h.score} / {h.max_score}
                      </td>
                      <td className="py-3 pr-4 font-mono text-slate-700">
                        {h.ga_score} / {h.tech_score}
                      </td>
                      <td className="py-3 pr-4 font-mono text-cyan-700">
                        {h.accuracy_percentage}%
                      </td>
                      <td className="py-3 pr-4 font-mono text-slate-500">
                        {formatDurationHMS(h.time_consumed_seconds)}
                      </td>
                      <td className="py-3 text-right">
                        <Link href={`/test/result/${h.attempt_id}`}>
                          <Button variant="ghost" size="sm">
                            Review
                          </Button>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Generated Mocks Ready to Reattempt */}
      {overview.mock_tests.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-lg font-semibold text-slate-900">Previously Generated Mocks</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {overview.mock_tests.map((t) => (
              <Card key={t.id} className="p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <Badge variant="default">{t.test_type.replace("full_mock_", "")}</Badge>
                  <span className="text-xs font-mono text-slate-500 flex items-center gap-1">
                    <Timer className="w-3.5 h-3.5" /> {t.duration_minutes}m
                  </span>
                </div>
                <div className="text-sm font-semibold text-slate-900">{t.title}</div>
                <div className="text-xs text-slate-500 font-mono">
                  {t.total_questions} Questions • {t.total_marks} Marks
                </div>
                {t.warning && (
                  <div className="text-[11px] text-amber-700 flex items-start gap-1.5">
                    <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                    <span>{t.warning}</span>
                  </div>
                )}
                <Button variant="secondary" size="sm" className="w-full" onClick={() => launchExistingMock(t.id)}>
                  <Play className="w-3.5 h-3.5" /> Attempt Again
                </Button>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
