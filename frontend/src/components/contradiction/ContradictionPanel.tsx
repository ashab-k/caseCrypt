"use client";

import { useMemo, useState } from "react";
import { ContradictionCard } from "@/components/contradiction/ContradictionCard";
import type { Contradiction, ContradictionStatus } from "@/types";

const TABS: { id: ContradictionStatus | "all"; label: string }[] = [
  { id: "all", label: "All" },
  { id: "pending", label: "Pending" },
  { id: "reviewed", label: "Reviewed" },
  { id: "dismissed", label: "Dismissed" },
];

export function ContradictionPanel({
  flags,
  scanning,
  notice,
  onScan,
  onUpdate,
}: {
  flags: Contradiction[];
  scanning: boolean;
  notice?: string | null;
  onScan: () => Promise<void>;
  onUpdate: (
    flagId: string,
    status: ContradictionStatus,
    notes?: string,
  ) => Promise<void>;
}) {
  const [tab, setTab] = useState<ContradictionStatus | "all">("pending");
  const [busyId, setBusyId] = useState<string | null>(null);

  const counts = useMemo(() => {
    return {
      all: flags.length,
      pending: flags.filter((f) => f.status === "pending").length,
      reviewed: flags.filter((f) => f.status === "reviewed").length,
      dismissed: flags.filter((f) => f.status === "dismissed").length,
    };
  }, [flags]);

  const visible = flags.filter((flag) => tab === "all" || flag.status === tab);

  async function handleUpdate(
    flagId: string,
    status: ContradictionStatus,
    notes?: string,
  ) {
    setBusyId(flagId);
    try {
      await onUpdate(flagId, status, notes);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section className="border border-line bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-ink">Contradiction detection</h2>
          <p className="mt-1 text-sm text-muted">
            Cross-document conflicts for lawyer review. Requires at least two extracted files.
          </p>
        </div>
        <button
          type="button"
          disabled={scanning}
          onClick={() => onScan()}
          className="rounded-md bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent-hover disabled:opacity-50"
        >
          {scanning ? "Scanning…" : flags.length ? "Re-scan case" : "Scan for contradictions"}
        </button>
      </div>

      {notice && (
        <p className="mt-3 rounded-md bg-paper px-3 py-2 text-xs leading-relaxed text-slate">
          {notice}
        </p>
      )}

      <div className="mt-4 flex flex-wrap gap-2">
        {TABS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={
              tab === item.id
                ? "border border-accent bg-accent-soft px-3 py-1 text-xs font-semibold text-ink"
                : "border border-line px-3 py-1 text-xs font-medium text-muted hover:border-accent"
            }
          >
            {item.label} ({counts[item.id]})
          </button>
        ))}
      </div>

      {visible.length === 0 ? (
        <p className="mt-5 text-sm text-muted">
          {flags.length === 0
            ? "No contradiction flags yet. Run a scan after extracting multiple documents."
            : `No ${tab === "all" ? "" : tab + " "}flags in this view.`}
        </p>
      ) : (
        <ul className="mt-5 space-y-4">
          {visible.map((flag) => (
            <li key={flag.id}>
              <ContradictionCard
                flag={flag}
                busy={busyId === flag.id}
                onUpdate={(status, notes) => handleUpdate(flag.id, status, notes)}
              />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
