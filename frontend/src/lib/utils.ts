import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDurationHMS(totalSeconds: number): string {
  const sec = Math.max(0, Math.floor(totalSeconds));
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  if (h > 0) {
    return `${h}h ${m.toString().padStart(2, "0")}m`;
  }
  return `${m}m ${s.toString().padStart(2, "0")}s`;
}

export function formatTimerClock(totalSeconds: number): string {
  const sec = Math.max(0, Math.floor(totalSeconds));
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  return `${h.toString().padStart(2, "0")}:${m.toString().padStart(2, "0")}:${s
    .toString()
    .padStart(2, "0")}`;
}

export function formatAnswerDisplay(ans: unknown): string {
  if (ans === null || ans === undefined || ans === "") return "Unattempted";
  if (Array.isArray(ans)) {
    if (ans.length === 0) return "Unattempted";
    if (ans.length === 2 && typeof ans[0] === "number" && typeof ans[1] === "number") {
      return ans[0] === ans[1] ? `${ans[0]}` : `${ans[0]} to ${ans[1]}`;
    }
    return ans.join(", ");
  }
  return String(ans);
}
