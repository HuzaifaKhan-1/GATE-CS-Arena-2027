"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  BookCheck,
  BookOpen,
  ClipboardCheck,
  Cpu,
  FileText,
  Home,
  Menu,
  NotebookPen,
  PlaySquare,
  Settings,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: Home },
  { href: "/lectures", label: "Video Lectures", icon: PlaySquare },
  { href: "/pyqs", label: "PYQ Practice", icon: FileText },
  { href: "/subject-tests", label: "Subject Tests", icon: ClipboardCheck },
  { href: "/mocks", label: "Full-Length Mocks", icon: Cpu },
  { href: "/mistakes", label: "Mistake Notebook", icon: NotebookPen },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/syllabus", label: "Syllabus Tracker", icon: BookCheck },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  const isCbtExam = pathname?.startsWith("/test/") && !pathname?.startsWith("/test/result/");

  if (isCbtExam) {
    return <div className="min-h-screen bg-slate-50 text-slate-900">{children}</div>;
  }

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      {/* Mobile Header */}
      <div className="lg:hidden fixed top-0 inset-x-0 z-40 h-14 border-b border-slate-200 bg-white/95 backdrop-blur-md flex items-center justify-between px-4">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="h-7 w-7 rounded-lg bg-gradient-to-br from-indigo-600 to-cyan-500 flex items-center justify-center text-xs font-bold text-white shadow-xs">
            G
          </div>
          <span className="font-semibold text-sm tracking-tight text-slate-900">GATE CS ARENA 2027</span>
        </Link>
        <button
          onClick={() => setMobileOpen(!mobileOpen)}
          className="p-2 rounded-lg text-slate-500 hover:text-slate-900 hover:bg-slate-100"
          aria-label="Toggle Menu"
        >
          {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </div>

      {/* Mobile Drawer Backdrop */}
      {mobileOpen && (
        <div
          className="lg:hidden fixed inset-0 z-40 bg-slate-900/25 backdrop-blur-xs"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={cn(
          "fixed lg:sticky top-0 left-0 z-50 h-screen w-64 shrink-0 border-r border-slate-200 bg-white flex flex-col transition-transform duration-200",
          mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        )}
      >
        <div className="h-16 px-5 border-b border-slate-200 flex items-center gap-3">
          <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-indigo-600 via-indigo-500 to-cyan-500 flex items-center justify-center text-xs font-bold text-white shadow-sm">
            CS
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-slate-900">
              GATE CS ARENA
            </div>
            <div className="text-[11px] font-mono font-medium text-indigo-600">TARGET 2027</div>
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active =
              item.href === "/"
                ? pathname === "/"
                : pathname === item.href || pathname?.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={cn(
                  "flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-all duration-150",
                  active
                    ? "bg-indigo-50 text-indigo-700 border border-indigo-200/80 shadow-2xs"
                    : "text-slate-600 hover:text-slate-900 hover:bg-slate-100/80 border border-transparent"
                )}
              >
                <Icon className={cn("w-4 h-4 shrink-0", active ? "text-indigo-600" : "text-slate-400")} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-200">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-1.5">
            <div className="flex items-center gap-2 text-xs font-medium text-slate-800">
              <BookOpen className="w-3.5 h-3.5 text-indigo-600" />
              <span>Preparation Loop</span>
            </div>
            <p className="text-[11px] text-slate-500 leading-relaxed">
              Watch One-Shot → Unlock PYQ Test → Review Mistakes → Full Mock.
            </p>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 min-w-0 pt-14 lg:pt-0">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-7">{children}</div>
      </main>
    </div>
  );
}
