"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { api } from "@/lib/api";
import { AttemptResult } from "@/lib/types";
import { ResultReviewView } from "@/components/exam/ResultReviewView";

export default function TestResultPage() {
  const params = useParams<{ attemptId: string }>();
  const [result, setResult] = useState<AttemptResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params?.attemptId) return;
    api
      .get<AttemptResult>(`/tests/attempts/${params.attemptId}/result`)
      .then(setResult)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load result"));
  }, [params?.attemptId]);

  if (error) {
    return <div className="p-6 text-sm text-rose-600">{error}</div>;
  }

  if (!result) {
    return <div className="h-96 rounded-xl bg-slate-200 animate-pulse" />;
  }

  return <ResultReviewView initialResult={result} />;
}
