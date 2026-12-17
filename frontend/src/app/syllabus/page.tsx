"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, ChevronDown, ChevronRight } from "lucide-react";
import { api } from "@/lib/api";
import { SyllabusSummary, SyllabusTopic } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Badge, Card, CardContent, CardHeader, CardTitle, ProgressBar } from "@/components/ui/primitives";

export default function SyllabusPage() {
  const [syllabus, setSyllabus] = useState<SyllabusSummary | null>(null);
  const [expandedIds, setExpandedIds] = useState<Record<number, boolean>>({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<SyllabusSummary>("/syllabus")
      .then((data) => {
        setSyllabus(data);
        const initExpanded: Record<number, boolean> = {};
        data.subjects.slice(0, 3).forEach((s) => {
          initExpanded[s.id] = true;
        });
        setExpandedIds(initExpanded);
      })
      .finally(() => setLoading(false));
  }, []);

  const toggleTopicStep = async (
    subjectId: number,
    topic: SyllabusTopic,
    field: "concept_revised" | "pyqs_completed" | "topic_test_completed"
  ) => {
    const nextVal = !topic[field];
    const updated = await api.patch<SyllabusTopic>(`/syllabus/topics/${topic.id}`, {
      [field]: nextVal,
    });

    setSyllabus((prev) => {
      if (!prev) return prev;
      let grandCompleted = 0;
      let grandSteps = 0;

      const subjects = prev.subjects.map((s) => {
        const topics =
          s.id === subjectId
            ? s.topics.map((t) => (t.id === topic.id ? updated : t))
            : s.topics;
        const completedSteps = topics.reduce(
          (acc, t) =>
            acc +
            Number(t.concept_revised) +
            Number(t.pyqs_completed) +
            Number(t.topic_test_completed),
          0
        );
        const totalSteps = topics.length * 3;
        grandCompleted += completedSteps;
        grandSteps += totalSteps;
        return {
          ...s,
          topics,
          completed_steps: completedSteps,
          total_steps: totalSteps,
          completion_percent:
            totalSteps > 0 ? Number(((completedSteps / totalSteps) * 100).toFixed(1)) : 0,
        };
      });

      return {
        ...prev,
        subjects,
        completed_steps: grandCompleted,
        total_steps: grandSteps,
        overall_completion_percent:
          grandSteps > 0 ? Number(((grandCompleted / grandSteps) * 100).toFixed(1)) : 0,
      };
    });
  };

  if (loading || !syllabus) {
    return <div className="h-96 rounded-xl bg-slate-200 animate-pulse" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Official GATE CS 2027 Syllabus Tracker</h1>
          <p className="text-sm text-slate-500 mt-1">
            Track three independent checkpoints per topic: Concept Revised, PYQs Completed, and Topic Test Completed.
          </p>
        </div>
        <Card className="px-5 py-3 flex items-center gap-4">
          <div>
            <div className="text-[11px] text-slate-500">Overall Syllabus</div>
            <div className="text-xl font-mono font-bold text-indigo-600">
              {syllabus.overall_completion_percent}%
            </div>
          </div>
          <div className="w-32">
            <ProgressBar value={syllabus.overall_completion_percent} />
            <div className="text-[10px] text-slate-500 mt-1 font-mono">
              {syllabus.completed_steps}/{syllabus.total_steps} steps
            </div>
          </div>
        </Card>
      </div>

      <div className="space-y-4">
        {syllabus.subjects.map((subj) => {
          const isOpen = Boolean(expandedIds[subj.id]);
          return (
            <Card key={subj.id} className="overflow-hidden">
              <button
                onClick={() =>
                  setExpandedIds((prev) => ({ ...prev, [subj.id]: !prev[subj.id] }))
                }
                className="w-full text-left p-5 flex flex-wrap items-center justify-between gap-4 hover:bg-slate-50 transition-colors cursor-pointer"
              >
                <div className="flex items-center gap-3">
                  {isOpen ? (
                    <ChevronDown className="w-4 h-4 text-slate-500" />
                  ) : (
                    <ChevronRight className="w-4 h-4 text-slate-500" />
                  )}
                  <div>
                    <div className="flex items-center gap-2">
                      <Badge variant={subj.is_general_aptitude ? "cyan" : "indigo"}>
                        {subj.is_general_aptitude ? "GA" : `Section ${subj.section_number}`}
                      </Badge>
                      <h2 className="text-base font-semibold text-slate-900">{subj.name}</h2>
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">{subj.description}</p>
                  </div>
                </div>

                <div className="flex items-center gap-4">
                  <div className="w-36">
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-slate-500">{subj.total_topics} topics</span>
                      <span className="font-mono font-semibold text-indigo-600">
                        {subj.completion_percent}%
                      </span>
                    </div>
                    <ProgressBar value={subj.completion_percent} className="h-1.5" />
                  </div>
                </div>
              </button>

              {isOpen && (
                <div className="border-t border-slate-200 divide-y divide-slate-100">
                  <div className="grid grid-cols-12 px-5 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 bg-slate-50">
                    <div className="col-span-6">Syllabus Topic</div>
                    <div className="col-span-2 text-center">Concept Revised</div>
                    <div className="col-span-2 text-center">PYQs Done</div>
                    <div className="col-span-2 text-center">Topic Test</div>
                  </div>
                  {subj.topics.map((topic) => (
                    <div
                      key={topic.id}
                      className="grid grid-cols-12 items-center px-5 py-3 text-sm hover:bg-slate-50/80"
                    >
                      <div className="col-span-6 flex items-center gap-2 pr-3">
                        <CheckCircle2
                          className={cn(
                            "w-4 h-4 shrink-0",
                            topic.completion_percent === 100
                              ? "text-emerald-600"
                              : topic.completion_percent > 0
                              ? "text-amber-500"
                              : "text-slate-300"
                          )}
                        />
                        <span className="text-slate-800">{topic.name}</span>
                      </div>

                      {(
                        [
                          "concept_revised",
                          "pyqs_completed",
                          "topic_test_completed",
                        ] as const
                      ).map((field) => (
                        <div key={field} className="col-span-2 flex justify-center">
                          <input
                            type="checkbox"
                            checked={topic[field]}
                            onChange={() => toggleTopicStep(subj.id, topic, field)}
                            className="h-4 w-4 rounded accent-indigo-600 cursor-pointer"
                          />
                        </div>
                      ))}
                    </div>
                  ))}
                </div>
              )}
            </Card>
          );
        })}
      </div>
    </div>
  );
}
