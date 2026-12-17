"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { BarChart2, Clock, Lock, Play, RotateCcw, Unlock } from "lucide-react";
import { api } from "@/lib/api";
import { TestSummary } from "@/lib/types";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/primitives";

export default function SubjectTestsPage() {
  const router = useRouter();
  const [tests, setTests] = useState<TestSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<TestSummary[]>("/tests")
      .then(setTests)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load tests"))
      .finally(() => setLoading(false));
  }, []);

  const handleStart = async (testId: string, forceNew = false) => {
    setError(null);
    try {
      const session = await api.post<{ attempt_id: string }>(
        `/tests/${testId}/start?force_new=${forceNew}`
      );
      router.push(`/test/${session.attempt_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to start test");
    }
  };

  if (loading) {
    return <div className="h-96 rounded-xl bg-slate-200 animate-pulse" />;
  }

  const lectureTests = tests.filter((t) => t.test_type === "lecture_pyq");
  const otherTests = tests.filter((t) => t.test_type !== "lecture_pyq");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Subject-Wise PYQ Tests</h1>
          <p className="text-sm text-slate-500 mt-1">
            Each subject PYQ test unlocks automatically when you complete its corresponding One-Shot video lecture.
          </p>
        </div>
        <Link href="/lectures">
          <Button variant="outline" size="md">
            Go to Video Lectures
          </Button>
        </Link>
      </div>

      {error && (
        <div className="p-3 rounded-xl border border-rose-200 bg-rose-50 text-xs text-rose-700">
          {error}
        </div>
      )}

      {/* Lecture-Locked / Unlocked Tests */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {lectureTests.map((t) => (
          <Card
            key={t.id}
            className={
              t.is_locked
                ? "border-slate-200 bg-slate-50/70 opacity-90"
                : "border-indigo-200 bg-white"
            }
          >
            <CardHeader>
              <div className="flex items-center justify-between gap-2 mb-1">
                <Badge variant={t.is_locked ? "amber" : "emerald"}>
                  {t.is_locked ? (
                    <>
                      <Lock className="w-3 h-3" /> Locked
                    </>
                  ) : (
                    <>
                      <Unlock className="w-3 h-3" /> Unlocked
                    </>
                  )}
                </Badge>
                <span className="text-xs font-mono text-slate-500">
                  {t.total_questions} Qs • {t.total_marks} Marks
                </span>
              </div>
              <CardTitle className="text-base">{t.title}</CardTitle>
              <CardDescription className="line-clamp-2">{t.description}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex items-center justify-between text-xs text-slate-500">
                <span className="flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5" /> {t.duration_minutes} mins
                </span>
                <span>Attempts: {t.attempts_count}</span>
              </div>

              {t.best_score !== null && t.best_score !== undefined && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 flex justify-between text-xs">
                  <span className="text-slate-500">Best Score</span>
                  <span className="font-mono font-semibold text-emerald-700">
                    {t.best_score} / {t.total_marks} ({t.best_accuracy}%)
                  </span>
                </div>
              )}

              {t.is_locked ? (
                <Link href={`/lectures?lecture=${t.lecture_id || ""}`} className="block">
                  <Button variant="outline" size="sm" className="w-full">
                    <Lock className="w-3.5 h-3.5 text-amber-600" />
                    Watch Lecture to Unlock
                  </Button>
                </Link>
              ) : (
                <div className="flex gap-2">
                  <Button
                    variant="primary"
                    size="sm"
                    className="flex-1"
                    onClick={() => handleStart(t.id, t.attempts_count > 0)}
                  >
                    {t.attempts_count > 0 ? (
                      <>
                        <RotateCcw className="w-3.5 h-3.5" /> Reattempt
                      </>
                    ) : (
                      <>
                        <Play className="w-3.5 h-3.5" /> Start PYQ Test
                      </>
                    )}
                  </Button>
                  {t.last_attempt_id && (
                    <Link href={`/test/result/${t.last_attempt_id}`}>
                      <Button variant="secondary" size="sm">
                        <BarChart2 className="w-3.5 h-3.5" /> Review
                      </Button>
                    </Link>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Custom & Derived Tests */}
      {otherTests.length > 0 && (
        <div className="space-y-3 pt-2">
          <h2 className="text-lg font-semibold text-slate-900">Custom & Mistake Reattempt Tests</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {otherTests.map((t) => (
              <Card key={t.id}>
                <CardHeader>
                  <div className="flex items-center justify-between mb-1">
                    <Badge variant="cyan">{t.test_type}</Badge>
                    <span className="text-xs font-mono text-slate-500">
                      {t.total_questions} Qs • {t.total_marks} Marks
                    </span>
                  </div>
                  <CardTitle className="text-base">{t.title}</CardTitle>
                </CardHeader>
                <CardContent className="flex gap-2">
                  <Button variant="primary" size="sm" className="flex-1" onClick={() => handleStart(t.id, true)}>
                    <Play className="w-3.5 h-3.5" /> Start Test
                  </Button>
                  {t.last_attempt_id && (
                    <Link href={`/test/result/${t.last_attempt_id}`}>
                      <Button variant="secondary" size="sm">
                        Last Result
                      </Button>
                    </Link>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
