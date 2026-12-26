"use client";

import type { CustodyEvent } from "@/types";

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
      <table className="min-w-full text-left text-sm">
        <thead className="bg-paper text-xs uppercase tracking-wide text-muted">
          <tr>
            <th className="px-3 py-2 font-medium">Time</th>
            <th className="px-3 py-2 font-medium">Action</th>
            <th className="px-3 py-2 font-medium">Actor</th>
            <th className="px-3 py-2 font-medium">Block</th>
            <th className="px-3 py-2 font-medium">Hash</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line bg-white">
          {events.map((event) => (
            <tr key={event.tx_id}>
              <td className="whitespace-nowrap px-3 py-2 text-xs text-slate">
                {event.timestamp}
              </td>
              <td className="px-3 py-2 font-medium text-ink">{event.action}</td>
              <td className="px-3 py-2 text-slate [overflow-wrap:anywhere]">
                {event.performed_by}
              </td>
              <td className="px-3 py-2 text-slate">{event.block_index}</td>
              <td className="px-3 py-2 font-mono text-[11px] text-muted [overflow-wrap:anywhere]">
                {event.file_hash.slice(0, 16)}…
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
