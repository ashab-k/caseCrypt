"use client";

import { FormEvent, useEffect, useState } from "react";
import type { CaseChatHistoryItem, CaseChatResponse } from "@/types";

type Turn = {
  id?: string | null;
  question: string;
  result: CaseChatResponse;
  created_at?: string | null;
};

export function CaseChatDrawer({
  open,
  onClose,
  asking,
  onAsk,
  onLoadHistory,
  onClearHistory,
}: {
  open: boolean;
  onClose: () => void;
  asking: boolean;
  onAsk: (question: string) => Promise<CaseChatResponse>;
  onLoadHistory?: () => Promise<CaseChatHistoryItem[]>;
  onClearHistory?: () => Promise<void>;
}) {
  const [question, setQuestion] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  useEffect(() => {
    if (!open || !onLoadHistory) return;
    let active = true;
    const load = async () => {
      try {
        const items = await onLoadHistory();
        if (!active) return;
        setTurns(
          items.map((item) => ({
            id: item.id,
            question: item.question,
            created_at: item.created_at,
            result: {
              id: item.id,
              case_id: item.case_id,
              question: item.question,
              answer: item.answer,
              citations: item.citations,
              generation_mode: item.generation_mode,
              notice: item.notice,
              created_at: item.created_at,
            },
          })),
        );
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load chat history");
      } finally {
        if (active) setLoadingHistory(false);
      }
    };
    void Promise.resolve().then(() => {
      if (active) setLoadingHistory(true);
      return load();
    });
    return () => {
      active = false;
    };
  }, [open, onLoadHistory]);

  if (!open) return null;

  async function submit(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (text.length < 3 || asking) return;
    setError(null);
    try {
      const result = await onAsk(text);
      setTurns((previous) =>
        [
          {
            id: result.id,
            question: text,
            result,
            created_at: result.created_at,
          },
          ...previous,
        ].slice(0, 50),
      );
      setQuestion("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Case chat failed");
    }
  }

  async function handleClear() {
    if (!onClearHistory) return;
    setError(null);
    try {
      await onClearHistory();
      setTurns([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to clear chat history");
    }
  }

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-ink/30 animate-fade-in">
      <button
        type="button"
        aria-label="Close case chat"
        className="flex-1"
        onClick={onClose}
      />
      <aside className="flex h-full w-full max-w-md flex-col border-l border-line bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-line px-4 py-3">
          <div>
            <h2 className="text-lg font-semibold text-ink">Case Q&amp;A</h2>
            <p className="text-xs text-muted">
              Answers cite this case&apos;s extracted text and persist per case.
            </p>
          </div>
          <div className="flex items-center gap-3">
            {onClearHistory && turns.length > 0 && (
              <button
                type="button"
                onClick={handleClear}
                className="text-xs text-muted hover:text-danger"
              >
                Clear
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              className="text-sm text-muted hover:text-accent"
            >
              Close
            </button>
          </div>
        </div>

        <form onSubmit={submit} className="border-b border-line p-4">
          <label htmlFor="case-chat-q" className="text-xs font-medium text-muted">
            Ask about parties, timeline, claims, or documents
          </label>
          <textarea
            id="case-chat-q"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            rows={3}
            className="mt-2 w-full border border-line px-3 py-2 text-sm text-ink outline-none focus:border-accent"
            placeholder="e.g. What date was the affidavit filed?"
          />
          <button
            type="submit"
            disabled={asking || question.trim().length < 3}
            className="mt-3 rounded-md bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent-hover disabled:opacity-50"
          >
            {asking ? "Searching…" : "Ask"}
          </button>
          {error && <p className="mt-2 text-sm text-danger">{error}</p>}
        </form>

        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {loadingHistory && (
            <p className="text-xs text-muted">Loading saved conversation…</p>
          )}
          {!loadingHistory && turns.length === 0 && (
            <p className="text-sm text-muted">
              Ask a question to retrieve citation-grounded excerpts from this case.
            </p>
          )}
          {turns.map((turn, index) => (
            <article key={turn.id || `${turn.question}-${index}`} className="border border-line p-3">
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-semibold uppercase tracking-wide text-muted">You asked</p>
                {turn.created_at && (
                  <span className="text-[10px] text-muted">
                    {turn.created_at.replace("T", " ").slice(0, 16)}
                  </span>
                )}
              </div>
              <p className="mt-1 text-sm text-ink">{turn.question}</p>
              <p className="mt-3 whitespace-pre-wrap text-sm leading-relaxed text-slate">
                {turn.result.answer}
              </p>
              {turn.result.citations.length > 0 && (
                <ul className="mt-3 space-y-2">
                  {turn.result.citations.map((citation, citeIndex) => (
                    <li
                      key={`${citation.document_id}-${citeIndex}`}
                      className="border border-line bg-paper/80 px-2 py-2 text-xs text-slate"
                    >
                      <span className="font-semibold text-ink">
                        [{citeIndex + 1}] {citation.document_name}
                        {citation.page != null ? ` · p.${citation.page}` : ""}
                      </span>
                      <p className="mt-1 [overflow-wrap:anywhere]">{citation.quote}</p>
                    </li>
                  ))}
                </ul>
              )}
              <p className="mt-2 text-[11px] text-muted">{turn.result.notice}</p>
            </article>
          ))}
        </div>
      </aside>
    </div>
  );
}
