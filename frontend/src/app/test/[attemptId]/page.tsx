"use client";

import React, { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { TestAttemptSession } from "@/lib/types";
import { ExamInterface } from "@/components/exam/ExamInterface";

export default function TestSessionPage() {
  const params = useParams<{ attemptId: string }>();
  const router = useRouter();
  const [session, setSession] = useState<TestAttemptSession | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params?.attemptId) return;
    api
      .get<TestAttemptSession>(`/tests/attempts/${params.attemptId}`)
      .then((data) => {
        if (data.status === "submitted") {
          router.replace(`/test/result/${data.attempt_id}`);
          return;
        }
        setSession(data);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load test session"));
  }, [params?.attemptId, router]);

  if (error) {
    return (
      <div className="p-8 max-w-lg mx-auto text-center space-y-2">
        <h2 className="text-lg font-semibold text-rose-600">Cannot Open Exam Session</h2>
        <p className="text-sm text-slate-600">{error}</p>
      </div>
    );
  }

  if (!session) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">
        Loading GATE CBT Examination Console...
      </div>
    );
  }

  return <ExamInterface initialSession={session} />;
}
