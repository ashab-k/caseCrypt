"use client";

import { useState } from "react";
import { AuditTrailTable } from "@/components/blockchain/AuditTrailTable";
import type { EvidenceCertificate } from "@/types";

export function CertificateModal({
  certificate,
  onDownloadPdf,
  onClose,
}: {
  certificate: EvidenceCertificate;
  onDownloadPdf?: () => Promise<void>;
  onClose: () => void;
}) {
  const [pdfBusy, setPdfBusy] = useState(false);
  const [pdfError, setPdfError] = useState<string | null>(null);

  function downloadJson() {
    const blob = new Blob([JSON.stringify(certificate, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `casecrypt-65b-${certificate.certificate_id.slice(0, 8)}.json`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  async function handleDownloadPdf() {
    if (!onDownloadPdf) return;
    setPdfBusy(true);
    setPdfError(null);
    try {
      await onDownloadPdf();
    } catch (err) {
      setPdfError(err instanceof Error ? err.message : "Failed to download PDF certificate");
    } finally {
      setPdfBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4 animate-fade-in">
      <div className="max-h-[90vh] w-full max-w-4xl overflow-y-auto border border-line bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-accent">
              Electronic evidence certificate
            </p>
            <h2 className="mt-1 text-xl font-semibold text-ink">Section 65B / BSA 63</h2>
            <p className="mt-0.5 text-xs text-muted">{certificate.act_reference}</p>
          </div>
          <button type="button" onClick={onClose} className="text-sm text-muted hover:text-accent">
            Close
          </button>
        </div>

        <p className="mt-3 rounded-md bg-paper px-3 py-2 text-xs leading-relaxed text-slate">
          {certificate.notice}
        </p>

        <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-[11px] uppercase tracking-wide text-muted">Certificate ID</dt>
            <dd className="break-all font-mono text-xs text-ink">{certificate.certificate_id}</dd>
          </div>
          <div>
            <dt className="text-[11px] uppercase tracking-wide text-muted">Generated At</dt>
            <dd className="text-xs text-ink">{certificate.generated_at}</dd>
          </div>
          <div>
            <dt className="text-[11px] uppercase tracking-wide text-muted">Case</dt>
            <dd className="text-ink">{certificate.case_title}</dd>
          </div>
          <div>
            <dt className="text-[11px] uppercase tracking-wide text-muted">Document</dt>
            <dd className="text-ink [overflow-wrap:anywhere]">
              {certificate.document.original_name} ({certificate.document.file_size} bytes)
            </dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-[11px] uppercase tracking-wide text-muted">Genesis UPLOAD SHA-256</dt>
            <dd className="break-all font-mono text-xs text-ink">
              {certificate.cryptographic_proof.genesis_file_hash || "—"}
            </dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-[11px] uppercase tracking-wide text-muted">Ledger Status</dt>
            <dd className="text-xs text-slate">
              Chain {certificate.cryptographic_proof.ledger_chain_valid ? "valid" : "invalid"} ·{" "}
              {certificate.cryptographic_proof.ledger_block_count} blocks · Upload tx{" "}
              <span className="font-mono">{certificate.cryptographic_proof.upload_tx_id || "—"}</span>
            </dd>
          </div>
        </dl>

        <div className="mt-5">
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
            Chain of Custody ({certificate.chain_of_custody.length} event
            {certificate.chain_of_custody.length === 1 ? "" : "s"})
          </h3>
          <AuditTrailTable events={certificate.chain_of_custody} />
        </div>

        <div className="mt-4 space-y-1 text-xs leading-relaxed text-slate">
          <p>{certificate.system_certification.statement}</p>
          <ul className="list-disc pl-5 text-muted">
            {certificate.system_certification.limitations.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>

        {pdfError && <p className="mt-3 text-xs text-danger">{pdfError}</p>}

        <div className="mt-5 flex flex-wrap gap-2">
          {onDownloadPdf && (
            <button
              type="button"
              disabled={pdfBusy}
              onClick={handleDownloadPdf}
              className="rounded-md bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent-hover disabled:opacity-50"
            >
              {pdfBusy ? "Generating PDF…" : "Download PDF"}
            </button>
          )}
          <button
            type="button"
            onClick={downloadJson}
            className="rounded-md border border-line px-4 py-2 text-sm font-semibold text-ink hover:border-accent"
          >
            Download JSON
          </button>
          <button
            type="button"
            onClick={() => window.print()}
            className="rounded-md border border-line px-4 py-2 text-sm font-semibold text-ink hover:border-accent"
          >
            Print
          </button>
        </div>
      </div>
    </div>
  );
}
