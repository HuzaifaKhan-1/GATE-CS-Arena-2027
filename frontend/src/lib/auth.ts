import { api, setAuthToken } from "@/lib/api";
import { isSupabaseConfigured, supabase } from "@/lib/supabase";
import { User } from "@/lib/types";

export interface AuthResult {
  user: User | null;
  message: string;
}

export function normalizeEmail(email: string): string {
  return email.trim().toLowerCase();
}

export async function signInWithEmail(rawEmail: string, password: string): Promise<AuthResult> {
  const email = normalizeEmail(rawEmail);

  if (isSupabaseConfigured && supabase) {
    const { data, error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) {
      throw new Error(error.message);
    }
    const token = data.session?.access_token;
    if (!token) {
      throw new Error("No session token returned from Supabase.");
    }
    setAuthToken(token);
    const me = await api.get<User>("/auth/me");
    return { user: me, message: `Signed in as ${me.email}. Your progress is synced.` };
  }

  const res = await api.post<{ access_token: string; user: User }>("/auth/login", {
    email,
    password,
  });
  setAuthToken(res.access_token);
  return { user: res.user, message: `Signed in as ${res.user.email}. Your progress is synced.` };
}

export async function registerWithEmail(
  rawEmail: string,
  password: string,
  fullName: string
): Promise<AuthResult> {
  const email = normalizeEmail(rawEmail);
  const cleanName = fullName.trim() || "GATE Aspirant";

  if (isSupabaseConfigured && supabase) {
    const { data, error } = await supabase.auth.signUp({
      email,
      password,
      options: { data: { full_name: cleanName } },
    });
    if (error) {
      throw new Error(error.message);
    }
    const token = data.session?.access_token;
    if (token) {
      setAuthToken(token);
      const me = await api.get<User>("/auth/me");
      return { user: me, message: `Account created and signed in as ${me.email}.` };
    }
    return {
      user: null,
      message: "Confirmation email sent. Verify your email, then sign in to sync progress.",
    };
  }

  const res = await api.post<{ access_token: string; user: User }>("/auth/register", {
    email,
    password,
    full_name: cleanName,
    target_year: 2027,
  });
  setAuthToken(res.access_token);
  return { user: res.user, message: `Account created and signed in as ${res.user.email}.` };
}

export async function signOutSession(): Promise<void> {
  if (isSupabaseConfigured && supabase) {
    await supabase.auth.signOut();
  }
  setAuthToken(null);
}
