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

    // Replace $$...$$ block math
    let out = escaped.replace(/\$\$([\s\S]+?)\$\$/g, (_, expr) => {
      try {
        return katex.renderToString(expr.trim(), { displayMode: true, throwOnError: false });
      } catch {
        return `$$${expr}$$`;
      }
    });

    // Replace $...$ inline math
    out = out.replace(/\$([^$\n]+?)\$/g, (_, expr) => {
      try {
        return katex.renderToString(expr.trim(), { displayMode: false, throwOnError: false });
      } catch {
        return `$${expr}$`;
      }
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
