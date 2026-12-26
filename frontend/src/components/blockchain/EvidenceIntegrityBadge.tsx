"use client";

import type { IntegrityStatus } from "@/types";

const STYLES: Record<IntegrityStatus, string> = {
  INTACT: "border-accent bg-accent-soft text-accent",
  TAMPERED: "border-danger bg-red-50 text-danger",
  UNVERIFIED: "border-line bg-paper text-muted",
  MISSING: "border-danger bg-red-50 text-danger",
};

export function EvidenceIntegrityBadge({ status }: { status: IntegrityStatus }) {
  return (
    <span
      className={`inline-flex border px-2 py-0.5 text-xs font-semibold uppercase tracking-wide ${STYLES[status]}`}
    >
      {status}
    </span>
  );
}
