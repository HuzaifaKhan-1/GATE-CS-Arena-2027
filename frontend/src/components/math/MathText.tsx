"use client";

import React, { useMemo } from "react";
import katex from "katex";

/**
 * Renders plain text mixed with inline ($...$) or block ($$...$$) LaTeX expressions
 * safely using KaTeX while preserving newlines cleanly.
 */
export function MathText({
  text,
  className = "",
}: {
  text: string;
  className?: string;
}) {
  const renderedHtml = useMemo(() => {
    if (!text) return "";
    // Escape HTML first
    const escaped = text
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");

    // Stash math expressions before markdown bold/code formatting so KaTeX markup isn't altered
    const mathTokens: string[] = [];
    const stash = (rendered: string) => {
      const idx = mathTokens.length;
      mathTokens.push(rendered);
      return `@@MATH_TOKEN_${idx}@@`;
    };

    // Replace $$...$$ block math
    let out = escaped.replace(/\$\$([\s\S]+?)\$\$/g, (_, expr) => {
      try {
        return stash(katex.renderToString(expr.trim(), { displayMode: true, throwOnError: false }));
      } catch {
        return `$$${expr}$$`;
      }
    });

    // Replace $...$ inline math
    out = out.replace(/\$([^$\n]+?)\$/g, (_, expr) => {
      try {
        return stash(katex.renderToString(expr.trim(), { displayMode: false, throwOnError: false }));
      } catch {
        return `$${expr}$`;
      }
    });

    // Support **bold** and `inline code`
    out = out.replace(/\*\*(.+?)\*\*/g, '<strong class="font-semibold text-slate-900">$1</strong>');
    out = out.replace(
      /`([^`]+)`/g,
      '<code class="px-1 py-0.5 rounded bg-slate-900/10 font-mono text-[0.88em]">$1</code>'
    );

    mathTokens.forEach((html, idx) => {
      out = out.replace(`@@MATH_TOKEN_${idx}@@`, html);
    });

    return out.replace(/\n/g, "<br />");
  }, [text]);

  return (
    <div
      className={`leading-relaxed break-words ${className}`}
      dangerouslySetInnerHTML={{ __html: renderedHtml }}
    />
  );
}
