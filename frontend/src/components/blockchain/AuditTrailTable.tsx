"use client";

import type { CustodyEvent } from "@/types";

function formatDetails(details?: Record<string, unknown> | null): string {
  if (!details) return "—";
  const parts = Object.entries(details)
    .filter(([, value]) => value !== null && value !== undefined && value !== "")
    .map(([key, value]) => `${key}: ${typeof value === "string" ? value : JSON.stringify(value)}`);
  return parts.length ? parts.join(" · ") : "—";
}

export function AuditTrailTable({ events }: { events: CustodyEvent[] }) {
  if (events.length === 0) {
    return (
      <p className="text-sm text-muted">
        No custody events yet. Upload or verify a document to start the trail.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto border border-line">
      <table className="min-w-full text-left text-xs">
        <thead className="bg-paper text-[11px] uppercase tracking-wide text-muted">
          <tr>
            <th className="px-3 py-2 font-medium">Time (UTC)</th>
            <th className="px-3 py-2 font-medium">Action</th>
            <th className="px-3 py-2 font-medium">Actor / IP</th>
            <th className="px-3 py-2 font-medium">Block</th>
            <th className="px-3 py-2 font-medium">Full SHA-256 Digest</th>
            <th className="px-3 py-2 font-medium">TX / Details</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line bg-white">
          {events.map((event) => (
            <tr key={event.tx_id} className="align-top">
              <td className="whitespace-nowrap px-3 py-2 text-slate">
                {event.timestamp}
              </td>
              <td className="px-3 py-2 font-semibold text-ink">{event.action}</td>
              <td className="px-3 py-2 text-slate [overflow-wrap:anywhere]">
                <div>{event.performed_by}</div>
                {event.client_ip && (
                  <div className="mt-0.5 font-mono text-[10px] text-muted">{event.client_ip}</div>
                )}
              </td>
              <td className="px-3 py-2 font-mono text-slate">#{event.block_index}</td>
              <td className="px-3 py-2 font-mono text-[11px] text-ink break-all min-w-[260px]">
                {event.file_hash}
              </td>
              <td className="px-3 py-2 text-[11px] text-muted [overflow-wrap:anywhere] min-w-[180px]">
                <div className="font-mono text-[10px] text-slate">tx: {event.tx_id}</div>
                <div className="mt-0.5">{formatDetails(event.details)}</div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
