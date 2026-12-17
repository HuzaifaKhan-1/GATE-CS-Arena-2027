"use client";

import React, { useEffect, useState } from "react";
import { AlertCircle, Target } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";
import { AnalyticsDashboard } from "@/lib/types";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, ProgressBar } from "@/components/ui/primitives";

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsDashboard | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<AnalyticsDashboard>("/analytics")
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading || !data) {
    return <div className="h-96 rounded-xl bg-slate-200 animate-pulse" />;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Performance Analytics</h1>
        <p className="text-sm text-slate-500 mt-1">
          Real-time metrics computed strictly from your tracked lectures, solved PYQs, subject tests, and mock attempts.
        </p>
      </div>

      {/* Overall KPI Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        <Card className="p-4">
          <div className="text-xs text-slate-500">Syllabus Completion</div>
          <div className="text-xl font-mono font-bold text-indigo-600 mt-1">
            {data.syllabus_completion_percent}%
          </div>
          <ProgressBar value={data.syllabus_completion_percent} className="mt-2 h-1.5" />
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Video Completion</div>
          <div className="text-xl font-mono font-bold text-cyan-700 mt-1">
            {data.video_completion_percent}%
          </div>
          <ProgressBar value={data.video_completion_percent} className="mt-2 h-1.5" />
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">PYQs Attempted / Solved</div>
          <div className="text-xl font-mono font-bold text-emerald-600 mt-1">
            {data.pyqs_solved_correctly} / {data.pyqs_attempted}
          </div>
          <div className="text-[11px] text-slate-500 mt-1">
            Bank size: {data.total_pyqs_in_bank} PYQs
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Avg Test Accuracy</div>
          <div className="text-xl font-mono font-bold text-slate-900 mt-1">
            {data.current_average_accuracy}%
          </div>
          <div className="text-[11px] text-slate-500 mt-1">
            {data.subject_tests_completed} subject • {data.full_mocks_completed} mocks
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Study Hours / Best Mock</div>
          <div className="text-xl font-mono font-bold text-amber-600 mt-1">
            {data.total_study_hours}h
          </div>
          <div className="text-[11px] text-slate-500 mt-1">
            Best Mock: {data.best_mock_score !== null && data.best_mock_score !== undefined ? `${data.best_mock_score}/100` : "—"}
          </div>
        </Card>
      </div>

      {/* Internal Readiness Indicator */}
      <Card className="border-indigo-200 bg-gradient-to-br from-indigo-50/70 via-white to-white">
        <CardContent className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-indigo-700">
              <Target className="w-4 h-4" />
              <span>Internal GATE Preparation Readiness Indicator</span>
              <Badge variant="indigo">{data.readiness_label}</Badge>
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-mono font-bold text-slate-900">
                {data.readiness_score}
              </span>
              <span className="text-sm text-slate-500">/ 100</span>
            </div>
          </div>
          <div className="flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600 max-w-xl">
            <AlertCircle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <span>{data.readiness_disclaimer}</span>
          </div>
        </CardContent>
      </Card>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Daily Study Time (Hours)</CardTitle>
            <CardDescription>Video lectures, PYQ practice, and full mocks over the last 14 days</CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.daily_study_chart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fill: "#64748b", fontSize: 11 }} />
                <YAxis tick={{ fill: "#64748b", fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: "#ffffff", borderColor: "#e2e8f0", color: "#0f172a", fontSize: "12px" }} />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Bar dataKey="video_hours" stackId="a" name="Video" fill="#4f46e5" />
                <Bar dataKey="practice_hours" stackId="a" name="Practice" fill="#0891b2" />
                <Bar dataKey="mock_hours" stackId="a" name="Mocks" fill="#059669" />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Subject-wise Accuracy & Correct vs Incorrect</CardTitle>
            <CardDescription>Comparison across all official GATE CS sections</CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.subject_analytics}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="short_name" tick={{ fill: "#64748b", fontSize: 10 }} />
                <YAxis tick={{ fill: "#64748b", fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: "#ffffff", borderColor: "#e2e8f0", color: "#0f172a", fontSize: "12px" }} />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Bar dataKey="pyq_correct" name="Correct" fill="#059669" />
                <Bar dataKey="pyq_incorrect" name="Incorrect" fill="#e11d48" />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Weekly Study Hours & Tests Completed</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.weekly_progress_chart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="week" tick={{ fill: "#64748b", fontSize: 11 }} />
                <YAxis tick={{ fill: "#64748b", fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: "#ffffff", borderColor: "#e2e8f0", color: "#0f172a", fontSize: "12px" }} />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Bar dataKey="study_hours" name="Study Hours" fill="#4f46e5" />
                <Bar dataKey="tests_completed" name="Tests Completed" fill="#0891b2" />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Mock Scores Over Time</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            {data.mock_scores_chart.length === 0 ? (
              <div className="h-full flex items-center justify-center text-xs text-slate-500">
                Complete a full-length mock test to plot your mock score progression.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.mock_scores_chart}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fill: "#64748b", fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fill: "#64748b", fontSize: 11 }} />
                  <Tooltip contentStyle={{ backgroundColor: "#ffffff", borderColor: "#e2e8f0", color: "#0f172a", fontSize: "12px" }} />
                  <Line type="monotone" dataKey="score" name="Score" stroke="#4f46e5" strokeWidth={2.5} />
                  <Line type="monotone" dataKey="accuracy" name="Accuracy %" stroke="#0891b2" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Topic Strengths & Weaknesses */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-emerald-700">Strongest Topics</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {data.topic_strengths.length === 0 ? (
              <p className="text-xs text-slate-500">Solve more topic PYQs to identify strengths.</p>
            ) : (
              data.topic_strengths.map((t) => (
                <div key={t.topic_id} className="flex items-center justify-between text-xs border border-slate-200 bg-slate-50 rounded-lg px-3 py-2">
                  <span className="text-slate-800">{t.topic_name} ({t.subject_name})</span>
                  <Badge variant="emerald">{t.accuracy}% ({t.correct}/{t.attempted})</Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-rose-700">Weakest Topics (Needs Attention)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {data.topic_weaknesses.length === 0 ? (
              <p className="text-xs text-slate-500">No weak topics detected yet.</p>
            ) : (
              data.topic_weaknesses.map((t) => (
                <div key={t.topic_id} className="flex items-center justify-between text-xs border border-slate-200 bg-slate-50 rounded-lg px-3 py-2">
                  <span className="text-slate-800">{t.topic_name} ({t.subject_name})</span>
                  <Badge variant="rose">{t.accuracy}% ({t.incorrect} wrong)</Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Subject-wise Detailed Matrix */}
      <Card>
        <CardHeader>
          <CardTitle>Subject-Wise Performance Matrix</CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 text-slate-500">
              <tr>
                <th className="py-2.5 pr-4">Subject</th>
                <th className="py-2.5 pr-4">Video</th>
                <th className="py-2.5 pr-4">PYQs Attempted</th>
                <th className="py-2.5 pr-4">Accuracy</th>
                <th className="py-2.5 pr-4">Avg Time / Q</th>
                <th className="py-2.5">Focus Topics</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.subject_analytics.map((s) => (
                <tr key={s.subject_id}>
                  <td className="py-3 pr-4 font-medium text-slate-900">{s.subject_name}</td>
                  <td className="py-3 pr-4 font-mono text-slate-700">{s.video_progress}%</td>
                  <td className="py-3 pr-4 font-mono text-slate-700">
                    {s.pyq_attempted} / {s.pyq_total}
                  </td>
                  <td className="py-3 pr-4 font-mono text-cyan-700">{s.accuracy}%</td>
                  <td className="py-3 pr-4 font-mono text-slate-500">{s.avg_time_seconds}s</td>
                  <td className="py-3 text-slate-500">
                    {s.weakest_topics.length > 0 ? s.weakest_topics.join(", ") : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
