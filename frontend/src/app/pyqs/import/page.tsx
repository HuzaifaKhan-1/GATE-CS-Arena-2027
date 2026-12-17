"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, ArrowLeft, CheckCircle2, FileUp, UploadCloud } from "lucide-react";
import { api, MEDIA_BASE } from "@/lib/api";
import { Subject, SyllabusSummary } from "@/lib/types";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Select } from "@/components/ui/primitives";

interface ImportBatch {
  id: string;
  exam_year: number;
  paper_set: string;
  question_pdf_filename?: string;
  answer_key_pdf_filename?: string;
  status: string;
  total_extracted: number;
  flagged_count: number;
  created_at: string;
}

interface StagedQuestion {
  id: string;
  question_number: string;
  question_type: "MCQ" | "MSQ" | "NAT";
  marks: number;
  subject_id?: number | null;
  topic_id?: number | null;
  question_text: string;
  options: Array<{ label: string; text: string }>;
  extracted_answer: unknown;
  image_paths: string[];
  extraction_confidence: number;
  validation_errors: string[];
  review_status: "pending" | "approved" | "rejected" | "published";
}

export default function PYQImportPage() {
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [batches, setBatches] = useState<ImportBatch[]>([]);
  const [selectedBatchId, setSelectedBatchId] = useState<string | null>(null);
  const [staged, setStaged] = useState<StagedQuestion[]>([]);

  // Upload form
  const [examYear, setExamYear] = useState(2025);
  const [paperSet, setPaperSet] = useState("CS1");
  const [sourceUrl, setSourceUrl] = useState("");
  const [qpFile, setQpFile] = useState<File | null>(null);
  const [akFile, setAkFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const loadAll = async () => {
    const [syl, bList] = await Promise.all([
      api.get<SyllabusSummary>("/syllabus"),
      api.get<ImportBatch[]>("/importer/batches"),
    ]);
    setSubjects(syl.subjects);
    setBatches(bList);
    if (!selectedBatchId && bList.length > 0) {
      setSelectedBatchId(bList[0].id);
    }
  };

  useEffect(() => {
    void loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!selectedBatchId) return;
    api
      .get<{ questions: StagedQuestion[] }>(`/importer/batches/${selectedBatchId}/questions`)
      .then((res) => setStaged(res.questions));
  }, [selectedBatchId]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!qpFile) return;
    setUploading(true);
    setMsg(null);
    try {
      const fd = new FormData();
      fd.append("exam_year", String(examYear));
      fd.append("paper_set", paperSet);
      if (sourceUrl) fd.append("source_url", sourceUrl);
      fd.append("question_pdf", qpFile);
      if (akFile) fd.append("answer_key_pdf", akFile);

      const res = await api.post<{ batch_id: string; total_extracted: number; flagged_count: number }>(
        "/importer/upload",
        fd
      );
      setMsg(
        `Extracted ${res.total_extracted} questions (${res.flagged_count} flagged for verification). Review before publishing.`
      );
      await loadAll();
      setSelectedBatchId(res.batch_id);
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const updateStaged = async (id: string, patch: Record<string, unknown>) => {
    const res = await api.patch<{ review_status: StagedQuestion["review_status"]; validation_errors: string[] }>(
      `/importer/staged/${id}`,
      patch
    );
    setStaged((prev) =>
      prev.map((s) =>
        s.id === id
          ? {
              ...s,
              ...patch,
              review_status: res.review_status,
              validation_errors: res.validation_errors,
            }
          : s
      )
    );
  };

  const publishBatch = async (publishAllValid: boolean) => {
    if (!selectedBatchId) return;
    const res = await api.post<{ published_count: number; errors: Array<{ question_number: string; error: string }> }>(
      `/importer/batches/${selectedBatchId}/publish?publish_all_valid=${publishAllValid}`
    );
    setMsg(
      `Published ${res.published_count} verified PYQs into your question bank.${
        res.errors.length ? ` (${res.errors.length} skipped due to duplicates or missing fields)` : ""
      }`
    );
    const refreshed = await api.get<{ questions: StagedQuestion[] }>(
      `/importer/batches/${selectedBatchId}/questions`
    );
    setStaged(refreshed.questions);
    await loadAll();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link href="/pyqs" className="text-xs text-indigo-600 hover:underline inline-flex items-center gap-1 mb-1">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to PYQ Bank
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">PYQ PDF Import & Verification Pipeline</h1>
          <p className="text-sm text-slate-500 mt-1">
            Upload official GATE Question Paper & Answer Key PDFs (2007–2026). Figures are cropped automatically and ambiguous extractions are flagged for review before publishing.
          </p>
        </div>
      </div>

      {msg && (
        <div className="p-3 rounded-xl border border-indigo-200 bg-indigo-50 text-xs text-indigo-800">
          {msg}
        </div>
      )}

      {/* Upload PDF Form */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <UploadCloud className="w-4 h-4 text-indigo-600" />
            Upload Official GATE Paper & Answer Key
          </CardTitle>
          <CardDescription>
            Supports PyMuPDF text extraction, pdfplumber key table parsing, figure cropping, and OCR fallback for scanned PDFs.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleUpload} className="grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
            <div className="space-y-1">
              <label className="text-xs text-slate-600">Exam Year</label>
              <Input
                type="number"
                min={2007}
                max={2027}
                value={examYear}
                onChange={(e) => setExamYear(Number(e.target.value))}
                required
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs text-slate-600">Paper Set</label>
              <Input value={paperSet} onChange={(e) => setPaperSet(e.target.value)} required />
            </div>
            <div className="space-y-1 md:col-span-3">
              <label className="text-xs text-slate-600">Official Source Portal URL</label>
              <Input
                placeholder="https://gate2025.iitr.ac.in/..."
                value={sourceUrl}
                onChange={(e) => setSourceUrl(e.target.value)}
              />
            </div>
            <div className="space-y-1 md:col-span-2">
              <label className="text-xs text-slate-600">Question Paper PDF</label>
              <input
                type="file"
                accept=".pdf"
                onChange={(e) => setQpFile(e.target.files?.[0] || null)}
                required
                className="text-xs text-slate-700 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border file:border-slate-200 file:bg-slate-100 file:text-slate-800 cursor-pointer"
              />
            </div>
            <div className="space-y-1 md:col-span-2">
              <label className="text-xs text-slate-600">Official Answer Key PDF</label>
              <input
                type="file"
                accept=".pdf"
                onChange={(e) => setAkFile(e.target.files?.[0] || null)}
                className="text-xs text-slate-700 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border file:border-slate-200 file:bg-slate-100 file:text-slate-800 cursor-pointer"
              />
            </div>
            <Button type="submit" variant="primary" disabled={uploading}>
              <FileUp className="w-4 h-4" />
              {uploading ? "Extracting..." : "Extract & Stage"}
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Staging Batches & Review Table */}
      {batches.length > 0 && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <span className="text-xs text-slate-600">Select Batch:</span>
              <Select
                value={selectedBatchId || ""}
                onChange={(e) => setSelectedBatchId(e.target.value)}
                className="w-64"
              >
                {batches.map((b) => (
                  <option key={b.id} value={b.id}>
                    GATE {b.exam_year} {b.paper_set} ({b.total_extracted} Qs, {b.flagged_count} flagged)
                  </option>
                ))}
              </Select>
            </div>

            <div className="flex gap-2">
              <Button variant="secondary" size="sm" onClick={() => publishBatch(false)}>
                Publish Approved Only
              </Button>
              <Button variant="primary" size="sm" onClick={() => publishBatch(true)}>
                <CheckCircle2 className="w-3.5 h-3.5" />
                Publish All Verified Questions
              </Button>
            </div>
          </div>

          <div className="space-y-3">
            {staged.map((s) => (
              <Card key={s.id} className="p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="indigo">{s.question_number}</Badge>
                    <Badge variant="cyan">{s.question_type}</Badge>
                    <Badge variant="default">+{s.marks} Marks</Badge>
                    <Badge variant="default">Conf: {Math.round(s.extraction_confidence * 100)}%</Badge>
                    <Badge
                      variant={
                        s.review_status === "published"
                          ? "emerald"
                          : s.review_status === "approved"
                          ? "cyan"
                          : s.review_status === "rejected"
                          ? "rose"
                          : "amber"
                      }
                    >
                      {s.review_status}
                    </Badge>
                  </div>

                  {s.review_status !== "published" && (
                    <div className="flex gap-1.5">
                      <Button
                        variant="success"
                        size="sm"
                        onClick={() => updateStaged(s.id, { review_status: "approved" })}
                      >
                        Approve
                      </Button>
                      <Button
                        variant="danger"
                        size="sm"
                        onClick={() => updateStaged(s.id, { review_status: "rejected" })}
                      >
                        Reject
                      </Button>
                    </div>
                  )}
                </div>

                {s.validation_errors.length > 0 && (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900 flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
                    <div>{s.validation_errors.join(" • ")}</div>
                  </div>
                )}

                <p className="text-xs text-slate-800 whitespace-pre-wrap">{s.question_text}</p>

                {s.image_paths.length > 0 && (
                  <div className="flex gap-2">
                    {s.image_paths.map((p, i) => (
                      <div key={i} className="border border-slate-200 bg-white p-1.5 rounded">
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img src={`${MEDIA_BASE}${p}`} alt="Extracted diagram" className="max-h-48" />
                      </div>
                    ))}
                  </div>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-2">
                  <Select
                    value={s.subject_id || ""}
                    onChange={(e) => updateStaged(s.id, { subject_id: Number(e.target.value) })}
                  >
                    <option value="">Assign Subject...</option>
                    {subjects.map((sub) => (
                      <option key={sub.id} value={sub.id}>
                        {sub.name}
                      </option>
                    ))}
                  </Select>
                  <Input
                    placeholder="Official Answer (e.g. A or A,C or 42)"
                    defaultValue={s.extracted_answer !== null && s.extracted_answer !== undefined ? JSON.stringify(s.extracted_answer) : ""}
                    onBlur={(e) => {
                      const raw = e.target.value.trim();
                      if (!raw) return;
                      try {
                        void updateStaged(s.id, { extracted_answer: JSON.parse(raw) });
                      } catch {
                        void updateStaged(s.id, { extracted_answer: raw });
                      }
                    }}
                  />
                  <Select
                    value={s.question_type}
                    onChange={(e) => updateStaged(s.id, { question_type: e.target.value })}
                  >
                    <option value="MCQ">MCQ</option>
                    <option value="MSQ">MSQ</option>
                    <option value="NAT">NAT</option>
                  </Select>
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
