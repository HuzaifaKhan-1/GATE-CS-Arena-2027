"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, LogIn, LogOut, ShieldCheck, UserPlus } from "lucide-react";
import { AUTH_CHANGED_EVENT, api, getAuthToken } from "@/lib/api";
import { registerWithEmail, signInWithEmail, signOutSession } from "@/lib/auth";
import { isSupabaseConfigured } from "@/lib/supabase";
import { AuthConfig, User } from "@/lib/types";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input } from "@/components/ui/primitives";

export default function SettingsPage() {
  const [user, setUser] = useState<User | null>(null);
  const [authConfig, setAuthConfig] = useState<AuthConfig | null>(null);
  const [fullName, setFullName] = useState("");
  const [targetYear, setTargetYear] = useState(2027);
  const [goalHours, setGoalHours] = useState(6);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [regName, setRegName] = useState("");
  const [hasToken, setHasToken] = useState(false);

  const loadUser = useCallback(async () => {
    try {
      const [me, cfg] = await Promise.all([
        api.get<User>("/auth/me"),
        api.get<AuthConfig>("/auth/config").catch(() => null),
      ]);
      setUser(me);
      setFullName(me.full_name);
      setTargetYear(me.target_year);
      setGoalHours(me.daily_study_goal_hours);
      if (cfg) setAuthConfig(cfg);
      setHasToken(Boolean(getAuthToken()));
    } catch (err) {
      setHasToken(Boolean(getAuthToken()));
      setErrorMsg(err instanceof Error ? err.message : "Failed to load user profile");
    }
  }, []);

  useEffect(() => {
    let active = true;
    const syncUser = async () => {
      if (!active) return;
      await loadUser();
    };
    void Promise.resolve().then(syncUser);
    const handler = () => {
      void loadUser();
    };
    window.addEventListener(AUTH_CHANGED_EVENT, handler);
    return () => {
      active = false;
      window.removeEventListener(AUTH_CHANGED_EVENT, handler);
    };
  }, [loadUser]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      const updated = await api.patch<User>("/auth/settings", {
        full_name: fullName,
        target_year: targetYear,
        daily_study_goal_hours: goalHours,
      });
      setUser(updated);
      setStatusMsg("Profile and daily study target saved.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to save preferences");
    }
  };

  const handleAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      const res =
        authMode === "login"
          ? await signInWithEmail(email, password)
          : await registerWithEmail(email, password, regName);
      setHasToken(Boolean(getAuthToken()));
      await loadUser();
      setStatusMsg(res.message);
      setPassword("");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Authentication failed";
      if (authMode === "login" && msg.includes("No password is set")) {
        setAuthMode("register");
      }
      setErrorMsg(msg);
    }
  };

  const handleLogout = async () => {
    setStatusMsg(null);
    setErrorMsg(null);
    await signOutSession();
    setHasToken(false);
    await loadUser();
    setStatusMsg("Signed out (reverted to guest local profile). Sign back in with your email anytime to restore your progress.");
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Settings & Account</h1>
        <p className="text-sm text-slate-500 mt-1">
          Sign in with your email to persist your GATE 2027 study progress, lectures, PYQs, and mocks across sessions.
        </p>
      </div>

      {statusMsg && (
        <div className="p-3 rounded-xl border border-indigo-200 bg-indigo-50 text-xs text-indigo-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-indigo-600 shrink-0" />
          <span>{statusMsg}</span>
        </div>
      )}

      {errorMsg && (
        <div className="p-3 rounded-xl border border-rose-200 bg-rose-50 text-xs text-rose-800 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {authConfig && authConfig.app_env === "production" && authConfig.database_persistent === false && (
        <div className="p-3.5 rounded-xl border border-amber-300 bg-amber-50 text-xs text-amber-900 flex items-start gap-2.5">
          <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold">Ephemeral Backend Database Detected:</span>{" "}
            The production API is currently running on local SQLite without a persistent{" "}
            <code className="font-mono">DATABASE_URL</code>. Configure a PostgreSQL{" "}
            <code className="font-mono">DATABASE_URL</code> (e.g. Supabase or Neon) on Render so user
            accounts and progress survive container restarts.
          </div>
        </div>
      )}

      {/* Profile Settings */}
      <Card>
        <CardHeader>
          <CardTitle>Aspirant Profile</CardTitle>
          <CardDescription>
            Currently active user: <span className="font-mono text-slate-800">{user?.email || "Loading..."}</span>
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
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-emerald-600" />
                Authentication & Cloud Sync
              </CardTitle>
              <CardDescription>
                Sign in with your email to access your saved progress across devices and sessions.
              </CardDescription>
            </div>
            <div className="flex items-center gap-2">
              {authConfig && (
                <Badge variant={authConfig.database_persistent ? "emerald" : "amber"}>
                  {authConfig.database_persistent ? "Persistent PostgreSQL" : "Local SQLite"}
                </Badge>
              )}
              <Badge variant={isSupabaseConfigured ? "emerald" : "default"}>
                {isSupabaseConfigured ? "Supabase Auth" : "JWT Auth"}
              </Badge>
            </div>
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
              type="button"
              variant={authMode === "login" ? "primary" : "outline"}
              size="sm"
              onClick={() => setAuthMode("login")}
            >
              <LogIn className="w-3.5 h-3.5" /> Sign In
            </Button>
            <Button
              type="button"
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
              minLength={6}
              required
            />
            <div className="sm:col-span-3">
              <Button type="submit" variant="secondary" size="sm">
                {authMode === "login" ? "Sign In with Email" : "Create Account"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
