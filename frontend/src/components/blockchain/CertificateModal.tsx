"use client";

import type { EvidenceCertificate } from "@/types";

export function CertificateModal({
  certificate,
  onClose,
}: {
  certificate: EvidenceCertificate;
  onClose: () => void;
}) {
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

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4 animate-fade-in">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto border border-line bg-white p-5 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-accent">
              Electronic evidence certificate
            </p>
            <h2 className="mt-1 text-xl font-semibold text-ink">Section 65B / BSA 63</h2>
          </div>
          <button type="button" onClick={onClose} className="text-sm text-muted hover:text-accent">
            Close
          </button>
        </div>

        <p className="mt-3 text-xs leading-relaxed text-slate">{certificate.notice}</p>

        <dl className="mt-4 space-y-2 text-sm">
          <div>
            <dt className="text-xs uppercase text-muted">Case</dt>
            <dd className="text-ink">{certificate.case_title}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-muted">Document</dt>
            <dd className="text-ink">{certificate.document.original_name}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-muted">Genesis SHA-256</dt>
            <dd className="break-all font-mono text-xs text-slate">
              {certificate.cryptographic_proof.genesis_file_hash || "—"}
            </dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-muted">Ledger</dt>
            <dd className="text-slate">
              Chain {certificate.cryptographic_proof.ledger_chain_valid ? "valid" : "invalid"} ·{" "}
              {certificate.cryptographic_proof.ledger_block_count} blocks · upload tx{" "}
              {certificate.cryptographic_proof.upload_tx_id?.slice(0, 8) || "—"}
            </dd>
          </div>
        </dl>

        <p className="mt-4 text-xs leading-relaxed text-slate">
          {certificate.system_certification.statement}
        </p>

        <div className="mt-5 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={downloadJson}
            className="rounded-md bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent-hover"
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
