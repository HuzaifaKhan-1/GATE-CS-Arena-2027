"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, LogIn, LogOut, ShieldCheck, UserPlus } from "lucide-react";
import { api, getAuthToken, setAuthToken } from "@/lib/api";
import { isSupabaseConfigured } from "@/lib/supabase";
import { User } from "@/lib/types";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input } from "@/components/ui/primitives";

export default function SettingsPage() {
  const [user, setUser] = useState<User | null>(null);
  const [fullName, setFullName] = useState("");
  const [targetYear, setTargetYear] = useState(2027);
  const [goalHours, setGoalHours] = useState(6);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [regName, setRegName] = useState("");
  const [hasToken, setHasToken] = useState(false);

  const loadUser = async () => {
    setHasToken(Boolean(getAuthToken()));
    const me = await api.get<User>("/auth/me");
    setUser(me);
    setFullName(me.full_name);
    setTargetYear(me.target_year);
    setGoalHours(me.daily_study_goal_hours);
  };

  useEffect(() => {
    void loadUser();
  }, []);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    const updated = await api.patch<User>("/auth/settings", {
      full_name: fullName,
      target_year: targetYear,
      daily_study_goal_hours: goalHours,
    });
    setUser(updated);
    setStatusMsg("Profile and daily study target saved.");
  };

  const handleAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    try {
      const endpoint = authMode === "login" ? "/auth/login" : "/auth/register";
      const body =
        authMode === "login"
          ? { email, password }
          : { email, password, full_name: regName || "GATE Aspirant", target_year: 2027 };
      const res = await api.post<{ access_token: string; user: User }>(endpoint, body);
      setAuthToken(res.access_token);
      setHasToken(true);
      await loadUser();
      setStatusMsg(`Signed in as ${res.user.email}`);
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Authentication failed");
    }
  };

  const handleLogout = async () => {
    setAuthToken(null);
    setHasToken(false);
    await loadUser();
    setStatusMsg("Signed out of custom account (reverted to default local aspirant profile).");
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Settings & Account</h1>
        <p className="text-sm text-slate-500 mt-1">
          Configure your GATE 2027 study goals, authentication session, and backend integration.
        </p>
      </div>

      {statusMsg && (
        <div className="p-3 rounded-xl border border-indigo-200 bg-indigo-50 text-xs text-indigo-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-indigo-600" />
          <span>{statusMsg}</span>
        </div>
      )}

      {/* Profile Settings */}
      <Card>
        <CardHeader>
          <CardTitle>Aspirant Profile</CardTitle>
          <CardDescription>
            Currently active user: <span className="font-mono text-slate-800">{user?.email}</span>
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSaveProfile} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="space-y-1.5">
                <label className="text-xs text-slate-600">Full Name</label>
                <Input value={fullName} onChange={(e) => setFullName(e.target.value)} required />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs text-slate-600">Target GATE Year</label>
                <Input
                  type="number"
                  value={targetYear}
                  onChange={(e) => setTargetYear(Number(e.target.value))}
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs text-slate-600">Daily Study Goal (Hours)</label>
                <Input
                  type="number"
                  step="0.5"
                  value={goalHours}
                  onChange={(e) => setGoalHours(Number(e.target.value))}
                />
              </div>
            </div>
            <Button type="submit" variant="primary" size="sm">
              Save Preferences
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Account Auth */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-emerald-600" />
                Authentication & Cloud Sync
              </CardTitle>
              <CardDescription>
                Supports JWT authentication + optional Supabase Auth when environment keys are provided.
              </CardDescription>
            </div>
            <Badge variant={isSupabaseConfigured ? "emerald" : "amber"}>
              {isSupabaseConfigured ? "Supabase Configured" : "Local Dev Mode Active"}
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {hasToken && (
            <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
              <span>Authenticated session active for {user?.email}</span>
              <Button variant="outline" size="sm" onClick={handleLogout}>
                <LogOut className="w-3.5 h-3.5" /> Sign Out
              </Button>
            </div>
          )}

          <div className="flex gap-2">
            <Button
              variant={authMode === "login" ? "primary" : "outline"}
              size="sm"
              onClick={() => setAuthMode("login")}
            >
              <LogIn className="w-3.5 h-3.5" /> Sign In
            </Button>
            <Button
              variant={authMode === "register" ? "primary" : "outline"}
              size="sm"
              onClick={() => setAuthMode("register")}
            >
              <UserPlus className="w-3.5 h-3.5" /> Create Account
            </Button>
          </div>

          <form onSubmit={handleAuth} className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {authMode === "register" && (
              <Input
                placeholder="Full Name"
                value={regName}
                onChange={(e) => setRegName(e.target.value)}
                required
              />
            )}
            <Input
              type="email"
              placeholder="Email address"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
            <Input
              type="password"
              placeholder="Password (min 6 chars)"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
            <div className="sm:col-span-3">
              <Button type="submit" variant="secondary" size="sm">
                {authMode === "login" ? "Sign In with JWT" : "Register Account"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
