"use client";

import React, { useState } from "react";
import { LogIn, UserPlus, X } from "lucide-react";
import { registerWithEmail, signInWithEmail } from "@/lib/auth";
import { Button, Input } from "@/components/ui/primitives";

interface AuthModalProps {
  open: boolean;
  onClose: () => void;
  onSuccess?: () => void;
}

export function AuthModal({ open, onClose, onSuccess }: AuthModalProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setSubmitting(true);
    try {
      const res =
        mode === "login"
          ? await signInWithEmail(email, password)
          : await registerWithEmail(email, password, fullName);
      if (res.user) {
        onSuccess?.();
        onClose();
        window.location.reload();
      } else {
        setInfo(res.message);
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Authentication failed";
      if (mode === "login" && msg.includes("No password is set")) {
        setMode("register");
      }
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-900/40 backdrop-blur-xs p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white shadow-xl p-6 space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              {mode === "login" ? "Sign In to Sync Progress" : "Create Account"}
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Sign in with the same email anytime to load your lectures, syllabus, PYQs, and mocks.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
            aria-label="Close"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="flex gap-2">
          <Button
            type="button"
            variant={mode === "login" ? "primary" : "outline"}
            size="sm"
            onClick={() => {
              setMode("login");
              setError(null);
            }}
          >
            <LogIn className="w-3.5 h-3.5" /> Sign In
          </Button>
          <Button
            type="button"
            variant={mode === "register" ? "primary" : "outline"}
            size="sm"
            onClick={() => {
              setMode("register");
              setError(null);
            }}
          >
            <UserPlus className="w-3.5 h-3.5" /> Create Account
          </Button>
        </div>

        {error && (
          <div className="p-2.5 rounded-lg border border-rose-200 bg-rose-50 text-xs text-rose-700">
            {error}
          </div>
        )}
        {info && (
          <div className="p-2.5 rounded-lg border border-emerald-200 bg-emerald-50 text-xs text-emerald-700">
            {info}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3">
          {mode === "register" && (
            <div className="space-y-1">
              <label className="text-xs text-slate-600">Full Name</label>
              <Input
                placeholder="Your name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
              />
            </div>
          )}
          <div className="space-y-1">
            <label className="text-xs text-slate-600">Email</label>
            <Input
              type="email"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1">
            <label className="text-xs text-slate-600">Password</label>
            <Input
              type="password"
              placeholder="Min 6 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              minLength={6}
              required
            />
          </div>
          <Button type="submit" variant="primary" size="md" className="w-full" disabled={submitting}>
            {submitting
              ? "Please wait..."
              : mode === "login"
                ? "Sign In"
                : "Create Account & Sign In"}
          </Button>
        </form>
      </div>
    </div>
  );
}
