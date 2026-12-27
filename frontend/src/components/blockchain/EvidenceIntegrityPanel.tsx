"use client";

import { FormEvent, useState } from "react";
import { AuditTrailTable } from "@/components/blockchain/AuditTrailTable";
import { CertificateModal } from "@/components/blockchain/CertificateModal";
import { EvidenceIntegrityBadge } from "@/components/blockchain/EvidenceIntegrityBadge";
import { VerifyButton } from "@/components/blockchain/VerifyButton";
import type {
  AuditTrail,
  CaseIntegritySummary,
  ChainStatus,
  EvidenceCertificate,
  TransferPayload,
  VerifyResult,
} from "@/types";

export function EvidenceIntegrityPanel({
  summary,
  chainStatus,
  onVerify,
  onVerifyAll,
  onLoadAuditTrail,
  onLoadCertificate,
  onDownloadCertificatePdf,
  onRecordTransfer,
  onDownloadDocument,
}: {
  summary: CaseIntegritySummary | null;
  chainStatus: ChainStatus | null;
  onVerify: (docId: string) => Promise<VerifyResult>;
  onVerifyAll: () => Promise<void>;
  onLoadAuditTrail: (docId: string) => Promise<AuditTrail>;
  onLoadCertificate: (docId: string) => Promise<EvidenceCertificate>;
  onDownloadCertificatePdf: (docId: string) => Promise<void>;
  onRecordTransfer: (docId: string, payload: TransferPayload) => Promise<void>;
  onDownloadDocument: (docId: string, originalName: string) => Promise<void>;
}) {
  const [verifyingId, setVerifyingId] = useState<string | null>(null);
  const [verifyingAll, setVerifyingAll] = useState(false);
  const [expandedDocId, setExpandedDocId] = useState<string | null>(null);
  const [auditTrails, setAuditTrails] = useState<Record<string, AuditTrail>>({});
  const [auditBusyId, setAuditBusyId] = useState<string | null>(null);
  const [certDocId, setCertDocId] = useState<string | null>(null);
  const [certificate, setCertificate] = useState<EvidenceCertificate | null>(null);
  const [certBusyId, setCertBusyId] = useState<string | null>(null);
  const [transferDocId, setTransferDocId] = useState<string | null>(null);
  const [transferRecipient, setTransferRecipient] = useState("");
  const [transferReason, setTransferReason] = useState("");
  const [transferNotes, setTransferNotes] = useState("");
  const [transferBusy, setTransferBusy] = useState(false);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleVerify(docId: string) {
    setVerifyingId(docId);
    setError(null);
    setFeedback(null);
    try {
      const result = await onVerify(docId);
      setFeedback(
        `${result.filename}: ${result.status}${
          result.tamper_detected ? " — hash mismatch or file missing!" : " — matches genesis UPLOAD digest."
        }`,
      );
      if (expandedDocId === docId) {
        const trail = await onLoadAuditTrail(docId);
        setAuditTrails((prev) => ({ ...prev, [docId]: trail }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setVerifyingId(null);
    }
  }

  async function handleVerifyAll() {
    setVerifyingAll(true);
    setError(null);
    setFeedback(null);
    try {
      await onVerifyAll();
      setFeedback("Re-hashed all case documents against the append-only ledger.");
      if (expandedDocId) {
        const trail = await onLoadAuditTrail(expandedDocId);
        setAuditTrails((prev) => ({ ...prev, [expandedDocId]: trail }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Bulk verification failed");
    } finally {
      setVerifyingAll(false);
    }
  }

  async function toggleAuditTrail(docId: string) {
    if (expandedDocId === docId) {
      setExpandedDocId(null);
      return;
    }
    setExpandedDocId(docId);
    setAuditBusyId(docId);
    setError(null);
    try {
      const trail = await onLoadAuditTrail(docId);
      setAuditTrails((prev) => ({ ...prev, [docId]: trail }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load audit trail");
    } finally {
      setAuditBusyId(null);
    }
  }

  async function openCertificate(docId: string) {
    setCertBusyId(docId);
    setError(null);
    try {
      const cert = await onLoadCertificate(docId);
      setCertDocId(docId);
      setCertificate(cert);
      if (expandedDocId === docId) {
        const trail = await onLoadAuditTrail(docId);
        setAuditTrails((prev) => ({ ...prev, [docId]: trail }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate certificate");
    } finally {
      setCertBusyId(null);
    }
  }

  async function submitTransfer(event: FormEvent, docId: string) {
    event.preventDefault();
    if (!transferRecipient.trim() || !transferReason.trim()) return;
    setTransferBusy(true);
    setError(null);
    setFeedback(null);
    try {
      await onRecordTransfer(docId, {
        recipient: transferRecipient.trim(),
        reason: transferReason.trim(),
        notes: transferNotes.trim() || undefined,
      });
      setTransferDocId(null);
      setTransferRecipient("");
      setTransferReason("");
      setTransferNotes("");
      setFeedback("Recorded TRANSFER custody event on ledger.");
      if (expandedDocId === docId) {
        const trail = await onLoadAuditTrail(docId);
        setAuditTrails((prev) => ({ ...prev, [docId]: trail }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record transfer");
    } finally {
      setTransferBusy(false);
    }
  }

  async function handleDownload(docId: string, originalName: string) {
    setDownloadingId(docId);
    setError(null);
    try {
      await onDownloadDocument(docId, originalName);
      if (expandedDocId === docId) {
        const trail = await onLoadAuditTrail(docId);
        setAuditTrails((prev) => ({ ...prev, [docId]: trail }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed");
    } finally {
      setDownloadingId(null);
    }
  }

  async function copyHash(docId: string, hash: string) {
    try {
      await navigator.clipboard.writeText(hash);
      setCopiedId(docId);
      setTimeout(() => setCopiedId((prev) => (prev === docId ? null : prev)), 1500);
    } catch {
      /* ignore clipboard restrictions */
    }
  }

  const allIntact =
    summary !== null &&
    summary.total_documents > 0 &&
    summary.intact === summary.total_documents &&
    summary.tampered === 0 &&
    summary.missing === 0;

  return (
    <section className="border border-line bg-white p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-ink">Evidence integrity &amp; chain of custody</h2>
          <p className="mt-1 text-sm text-muted">
            Append-only SHA-256 ledger verifying off-chain files against their upload digest.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {chainStatus && (
            <span
              className={`inline-flex border px-2.5 py-1 text-xs font-semibold uppercase tracking-wide ${
                chainStatus.valid
                  ? "border-accent bg-accent-soft text-accent"
                  : "border-danger bg-red-50 text-danger"
              }`}
              title={chainStatus.notice}
            >
              Ledger {chainStatus.valid ? "valid" : "invalid"} · {chainStatus.block_count} blocks ·{" "}
              {chainStatus.event_count} events
            </span>
          )}
          <button
            type="button"
            disabled={verifyingAll || !summary || summary.total_documents === 0}
            onClick={handleVerifyAll}
            className="rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-white hover:bg-accent-hover disabled:opacity-50"
          >
            {verifyingAll ? "Verifying all…" : "Verify all"}
          </button>
        </div>
      </div>

      {summary && (
        <div className="mt-4 grid gap-3 border border-line bg-paper/60 p-3 text-xs sm:grid-cols-4">
          <div>
            <span className="uppercase tracking-wide text-muted">Summary</span>
            <p className="mt-0.5 font-semibold text-ink">
              {allIntact
                ? `All ${summary.total_documents} document${summary.total_documents === 1 ? "" : "s"} intact`
                : `${summary.intact} of ${summary.total_documents} intact`}
            </p>
          </div>
          <div>
            <span className="uppercase tracking-wide text-muted">Tampered / Missing</span>
            <p
              className={`mt-0.5 font-semibold ${
                summary.tampered + summary.missing > 0 ? "text-danger" : "text-ink"
              }`}
            >
              {summary.tampered} tampered · {summary.missing} missing
            </p>
          </div>
          <div>
            <span className="uppercase tracking-wide text-muted">Unverified</span>
            <p className="mt-0.5 font-semibold text-ink">{summary.unverified}</p>
          </div>
          <div>
            <span className="uppercase tracking-wide text-muted">Tip Block Hash</span>
            <p className="mt-0.5 break-all font-mono text-[10px] text-slate">
              {chainStatus?.tip_hash || "—"}
            </p>
          </div>
        </div>
      )}

      {feedback && (
        <p className="mt-3 rounded-md bg-paper px-3 py-2 text-xs text-accent">{feedback}</p>
      )}
      {error && (
        <p className="mt-3 rounded-md bg-red-50 px-3 py-2 text-xs text-danger">{error}</p>
      )}

      {!summary ? (
        <p className="mt-4 text-sm text-muted">Loading integrity ledger…</p>
      ) : summary.documents.length === 0 ? (
        <p className="mt-4 text-sm text-muted">
          No documents uploaded yet. Uploading files automatically writes a genesis UPLOAD entry to the ledger.
        </p>
      ) : (
        <ul className="mt-5 space-y-4">
          {summary.documents.map((doc) => {
            const isExpanded = expandedDocId === doc.doc_id;
            const isTransferOpen = transferDocId === doc.doc_id;
            const trail = auditTrails[doc.doc_id];
            return (
              <li key={doc.doc_id} className="border border-line bg-white p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-ink [overflow-wrap:anywhere]">
                        {doc.filename}
                      </span>
                      <EvidenceIntegrityBadge status={doc.status} />
                      <span className="text-xs text-muted">
                        {doc.event_count} event{doc.event_count === 1 ? "" : "s"}
                        {doc.last_action ? ` · last: ${doc.last_action}` : ""}
                      </span>
                    </div>
                    <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                      <span className="uppercase tracking-wide text-muted">SHA-256:</span>
                      <code className="break-all font-mono text-[11px] text-ink bg-paper px-1.5 py-0.5 border border-line">
                        {doc.genesis_hash || "No genesis UPLOAD entry on ledger"}
                      </code>
                      {doc.genesis_hash && (
                        <button
                          type="button"
                          onClick={() => copyHash(doc.doc_id, doc.genesis_hash!)}
                          className="text-[11px] text-muted underline-offset-2 hover:text-accent hover:underline"
                        >
                          {copiedId === doc.doc_id ? "Copied" : "Copy"}
                        </button>
                      )}
                    </div>
                    {doc.last_event_at && (
                      <p className="mt-1 text-[11px] text-muted">
                        Last custody event: {doc.last_event_at}
                      </p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <VerifyButton
                      busy={verifyingId === doc.doc_id}
                      onVerify={() => handleVerify(doc.doc_id)}
                    />
                    <button
                      type="button"
                      onClick={() => toggleAuditTrail(doc.doc_id)}
                      className="rounded-md border border-line px-3 py-1.5 text-xs font-semibold text-ink hover:border-accent"
                    >
                      {isExpanded ? "Hide audit log" : "Audit log"}
                    </button>
                    <button
                      type="button"
                      disabled={certBusyId === doc.doc_id}
                      onClick={() => openCertificate(doc.doc_id)}
                      className="rounded-md border border-line px-3 py-1.5 text-xs font-semibold text-ink hover:border-accent disabled:opacity-50"
                    >
                      {certBusyId === doc.doc_id ? "Loading…" : "65B Certificate"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setTransferDocId(isTransferOpen ? null : doc.doc_id);
                        setTransferRecipient("");
                        setTransferReason("");
                        setTransferNotes("");
                      }}
                      className="rounded-md border border-line px-3 py-1.5 text-xs font-semibold text-ink hover:border-accent"
                    >
                      Transfer
                    </button>
                    <button
                      type="button"
                      disabled={downloadingId === doc.doc_id}
                      onClick={() => handleDownload(doc.doc_id, doc.filename)}
                      className="rounded-md border border-line px-3 py-1.5 text-xs font-semibold text-muted hover:border-accent hover:text-ink disabled:opacity-50"
                    >
                      {downloadingId === doc.doc_id ? "Downloading…" : "Download"}
                    </button>
                  </div>
                </div>

                {isTransferOpen && (
                  <form
                    onSubmit={(e) => submitTransfer(e, doc.doc_id)}
                    className="mt-4 grid gap-3 border border-line bg-paper/60 p-3 text-xs sm:grid-cols-3"
                  >
                    <div>
                      <label className="block font-medium text-muted">Recipient</label>
                      <input
                        type="text"
                        required
                        value={transferRecipient}
                        onChange={(e) => setTransferRecipient(e.target.value)}
                        placeholder="Senior Counsel / Forensic Lab"
                        className="mt-1 w-full border border-line bg-white px-2.5 py-1.5 text-ink outline-none focus:border-accent"
                      />
                    </div>
                    <div>
                      <label className="block font-medium text-muted">Reason</label>
                      <input
                        type="text"
                        required
                        value={transferReason}
                        onChange={(e) => setTransferReason(e.target.value)}
                        placeholder="Evidence review / court filing"
                        className="mt-1 w-full border border-line bg-white px-2.5 py-1.5 text-ink outline-none focus:border-accent"
                      />
                    </div>
                    <div>
                      <label className="block font-medium text-muted">Notes (optional)</label>
                      <input
                        type="text"
                        value={transferNotes}
                        onChange={(e) => setTransferNotes(e.target.value)}
                        placeholder="Seal ref or memo"
                        className="mt-1 w-full border border-line bg-white px-2.5 py-1.5 text-ink outline-none focus:border-accent"
                      />
                    </div>
                    <div className="flex gap-2 sm:col-span-3">
                      <button
                        type="submit"
                        disabled={transferBusy}
                        className="rounded-md bg-accent px-3 py-1.5 font-semibold text-white hover:bg-accent-hover disabled:opacity-50"
                      >
                        {transferBusy ? "Recording…" : "Log TRANSFER event"}
                      </button>
                      <button
                        type="button"
                        onClick={() => setTransferDocId(null)}
                        className="rounded-md border border-line bg-white px-3 py-1.5 font-semibold text-muted hover:text-ink"
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                )}

                {isExpanded && (
                  <div className="mt-4">
                    <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
                      Chain of custody audit log
                    </h3>
                    {auditBusyId === doc.doc_id ? (
                      <p className="text-xs text-muted">Loading audit trail…</p>
                    ) : trail ? (
                      <AuditTrailTable events={trail.events} />
                    ) : null}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {certificate && (
        <CertificateModal
          certificate={certificate}
          onDownloadPdf={
            certDocId ? () => onDownloadCertificatePdf(certDocId) : undefined
          }
          onClose={() => {
            setCertificate(null);
            setCertDocId(null);
          }}
        />
      )}
    </section>
  );
}
