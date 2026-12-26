"use client";

import { useState } from "react";
import type { Contradiction, ContradictionStatus } from "@/types";

const TYPE_LABEL: Record<string, string> = {
  temporal: "Temporal / Alibi",
  factual: "Factual",
  numerical: "Numerical",
  testimonial: "Testimonial",
};

export function ContradictionCard({
  flag,
  busy,
  onUpdate,
}: {
  flag: Contradiction;
  busy: boolean;
  onUpdate: (status: ContradictionStatus, notes?: string) => Promise<void>;
}) {
  const [notes, setNotes] = useState(flag.lawyer_notes || "");
  const [expanded, setExpanded] = useState(flag.status === "pending");

  return (
    <article className="border border-line bg-white p-4 animate-fade-in">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="border border-line bg-paper px-2 py-0.5 text-xs font-medium text-ink">
              {TYPE_LABEL[flag.type] || flag.type}
            </span>
            <span className="text-xs uppercase tracking-wide text-muted">
              {flag.confidence} confidence · NLI {flag.nli_score.toFixed(2)}
            </span>
          </div>
          <p className="mt-2 text-sm leading-relaxed text-slate">{flag.explanation}</p>
        </div>
        <button
          type="button"
          onClick={() => setExpanded((value) => !value)}
          className="text-xs font-medium text-accent hover:underline"
          aria-expanded={expanded}
        >
          {expanded ? "Collapse" : "Compare statements"}
        </button>
      </div>

      {expanded && (
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {[flag.statement_a, flag.statement_b].map((statement, index) => (
            <div key={`${flag.id}-${index}`} className="border border-line bg-paper/70 p-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                {statement.document_name}
                {statement.page != null ? ` · p.${statement.page}` : ""}
              </p>
              <p className="mt-2 text-sm leading-relaxed text-ink [overflow-wrap:anywhere]">
                {statement.text}
              </p>
            </div>
          ))}
        </div>
      )}

      {flag.status === "pending" && (
        <div className="mt-4 space-y-3 border-t border-line pt-4">
          <label className="block text-xs font-medium text-muted" htmlFor={`notes-${flag.id}`}>
            Lawyer notes (optional)
          </label>
          <textarea
            id={`notes-${flag.id}`}
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            rows={2}
            className="w-full border border-line bg-white px-3 py-2 text-sm text-ink outline-none focus:border-accent"
            placeholder="Add review notes for the file…"
          />
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => onUpdate("reviewed", notes)}
              className="rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-white hover:bg-accent-hover disabled:opacity-50"
            >
              Mark reviewed
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => onUpdate("dismissed", notes)}
              className="rounded-md border border-line px-3 py-1.5 text-sm font-semibold text-ink hover:border-accent disabled:opacity-50"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      {flag.status !== "pending" && flag.lawyer_notes && (
        <p className="mt-3 text-xs text-slate">
          Notes: {flag.lawyer_notes}
        </p>
      )}
    </article>
  );
}
