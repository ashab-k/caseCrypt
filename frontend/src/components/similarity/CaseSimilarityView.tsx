"use client";

import type { SimilarityResult } from "@/types";

export function CaseSimilarityView({
  result,
  computing,
  onCompute,
}: {
  result: SimilarityResult | null;
  computing: boolean;
  onCompute: () => Promise<void>;
}) {
  const matches = result?.matches || [];

  return (
    <section className="border border-line bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-ink">Case similarity</h2>
          <p className="mt-1 text-sm text-muted">
            Hybrid BM25 + semantic ranking against benchmarks and your other cases.
          </p>
        </div>
        <button
          type="button"
          disabled={computing}
          onClick={() => onCompute()}
          className="rounded-md border border-line px-4 py-2 text-sm font-semibold text-ink hover:border-accent disabled:opacity-50"
        >
          {computing ? "Computing…" : matches.length ? "Recompute" : "Find similar cases"}
        </button>
      </div>

      {result?.notice && (
        <p className="mt-3 rounded-md bg-paper px-3 py-2 text-xs leading-relaxed text-slate">
          {result.notice}
        </p>
      )}

      {matches.length === 0 ? (
        <p className="mt-5 text-sm text-muted">
          No similarity matches yet. Extract case facts, then compute similarity.
        </p>
      ) : (
        <ul className="mt-5 space-y-3">
          {matches.map((match) => (
            <li key={match.benchmark_case_id} className="border border-line p-4">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h3 className="font-semibold text-ink [overflow-wrap:anywhere]">
                  {match.case_title}
                </h3>
                <span className="text-sm font-semibold text-accent">
                  {(match.combined_score * 100).toFixed(0)}% combined
                </span>
              </div>
              <p className="mt-1 text-xs text-muted">
                Lexical {(match.lexical_score * 100).toFixed(0)}% · Semantic{" "}
                {(match.semantic_score * 100).toFixed(0)}% ·{" "}
                {match.source === "user_case" ? "Your case" : "Benchmark"}
              </p>
              {match.shared_sections.length > 0 && (
                <ul className="mt-3 flex flex-wrap gap-2">
                  {match.shared_sections.map((section) => (
                    <li
                      key={`${match.benchmark_case_id}-${section}`}
                      className="border border-line bg-accent-soft/60 px-2 py-0.5 text-xs text-ink"
                    >
                      {section}
                    </li>
                  ))}
                </ul>
              )}
              {match.summary_overlap && (
                <p className="mt-3 text-sm leading-relaxed text-slate">
                  {match.summary_overlap}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
