"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Nav } from "@/components/Nav";
import { AuthGuard } from "@/components/AuthGuard";
import { EvidenceIntegrityPanel } from "@/components/blockchain/EvidenceIntegrityPanel";
import { CaseChatDrawer } from "@/components/chat/CaseChatDrawer";
import { ContradictionPanel } from "@/components/contradiction/ContradictionPanel";
import { EntitiesPanel } from "@/components/extraction/EntitiesPanel";
import { CaseSimilarityView } from "@/components/similarity/CaseSimilarityView";
import { KnowledgeGraph } from "@/components/timeline/KnowledgeGraph";
import { TimelineView } from "@/components/timeline/TimelineView";
import { ApiError, api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import type {
  Case,
  CaseDocument,
  CaseEntities,
  CaseIntegritySummary,
  ChainStatus,
  Contradiction,
  ContradictionStatus,
  KnowledgeGraph as KnowledgeGraphData,
  SimilarityResult,
  Timeline,
  TransferPayload,
} from "@/types";

export default function CaseDetailPage() {
  return (
    <AuthGuard>
      <CaseDetailInner />
    </AuthGuard>
  );
}

function CaseDetailInner() {
  const params = useParams<{ id: string }>();
  const caseId = params.id;
  const [caseData, setCaseData] = useState<Case | null>(null);
  const [docs, setDocs] = useState<CaseDocument[]>([]);
  const [entities, setEntities] = useState<CaseEntities | null>(null);
  const [timeline, setTimeline] = useState<Timeline | null>(null);
  const [graph, setGraph] = useState<KnowledgeGraphData | null>(null);
  const [flags, setFlags] = useState<Contradiction[]>([]);
  const [similarity, setSimilarity] = useState<SimilarityResult | null>(null);
  const [integritySummary, setIntegritySummary] = useState<CaseIntegritySummary | null>(null);
  const [chainStatus, setChainStatus] = useState<ChainStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [extracting, setExtracting] = useState(false);
  const [extractNote, setExtractNote] = useState<string | null>(null);
  const [scanning, setScanning] = useState(false);
  const [scanNotice, setScanNotice] = useState<string | null>(null);
  const [computingSimilarity, setComputingSimilarity] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [asking, setAsking] = useState(false);

  const loadIntegrity = useCallback(async (id: string) => {
    const [summary, chain] = await Promise.all([
      api.getCaseIntegritySummary(id),
      api.getChainStatus(),
    ]);
    setIntegritySummary(summary);
    setChainStatus(chain);
  }, []);

  const loadIntelligence = useCallback(async (id: string) => {
    const [ents, tl, kg, contradictions, sim] = await Promise.all([
      api.getEntities(id),
      api.getTimeline(id),
      api.getKnowledgeGraph(id),
      api.listContradictions(id),
      api.getSimilarity(id),
    ]);
    setEntities(ents);
    setTimeline(tl);
    setGraph(kg);
    setFlags(contradictions);
    setSimilarity(sim);
    await loadIntegrity(id);
  }, [loadIntegrity]);

  useEffect(() => {
    if (!caseId) return;
    Promise.all([api.getCase(caseId), api.listDocuments(caseId)])
      .then(async ([c, d]) => {
        setCaseData(c);
        setDocs(d);
        await loadIntelligence(caseId);
      })
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Failed to load case"),
      );
  }, [caseId, loadIntelligence]);

  async function runExtraction(force = false) {
    if (!caseId) return;
    setExtracting(true);
    setError(null);
    setExtractNote(null);
    try {
      const result = await api.extractCase(caseId, force);
      setExtractNote(
        `Processed ${result.processed}, skipped ${result.skipped} already extracted.` +
          (result.failed.length ? ` Could not read ${result.failed.length}: ${result.failed.join("; ")}` : ""),
      );
      const refreshed = await api.listDocuments(caseId);
      setDocs(refreshed);
      await loadIntelligence(caseId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Extraction failed");
    } finally {
      setExtracting(false);
    }
  }

  async function runContradictionScan() {
    if (!caseId) return;
    setScanning(true);
    setError(null);
    setScanNotice("Queued contradiction scan…");
    try {
      let job = await api.startContradictionJob(caseId);
      while (job.status === "queued" || job.status === "running") {
        await new Promise((resolve) => setTimeout(resolve, 600));
        job = await api.getContradictionJob(caseId, job.job_id);
      }
      if (job.status === "failed" || !job.result) {
        throw new Error(job.error || "Contradiction scan failed");
      }
      const result = job.result;
      setScanNotice(
        `Found ${result.contradictions_found} flag(s) from ${result.pairs_evaluated} candidate pairs in ${result.scan_duration_ms} ms. ${result.notice}`,
      );
      setFlags(await api.listContradictions(caseId));
      await loadIntegrity(caseId);
    } catch (err) {
      setScanNotice(null);
      setError(err instanceof ApiError || err instanceof Error ? err.message : "Contradiction scan failed");
    } finally {
      setScanning(false);
    }
  }

  async function updateContradiction(
    flagId: string,
    status: ContradictionStatus,
    notes?: string,
  ) {
    if (!caseId) return;
    const updated = await api.updateContradiction(caseId, flagId, status, notes);
    setFlags((previous) => previous.map((flag) => (flag.id === updated.id ? updated : flag)));
  }

  async function runSimilarity() {
    if (!caseId) return;
    setComputingSimilarity(true);
    setError(null);
    try {
      setSimilarity(await api.computeSimilarity(caseId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Similarity computation failed");
    } finally {
      setComputingSimilarity(false);
    }
  }

  const unextracted = docs.filter((d) => !d.extracted).length;

  return (
    <>
      <Nav />
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-6">
        <Link href="/dashboard" className="text-sm text-muted hover:text-accent">
          ← Back to cases
        </Link>

        {error && (
          <p className="mt-4 rounded-md bg-red-50 px-3 py-2 text-sm text-danger">{error}</p>
        )}

        {!caseData && !error && (
          <p className="mt-8 text-sm text-muted">Loading case…</p>
        )}

        {caseData && (
          <>
            <div className="mt-4 flex flex-wrap items-end justify-between gap-4">
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-accent">
                  {caseData.case_type}
                </p>
                <h1 className="font-[family-name:var(--font-display)] text-4xl text-ink [overflow-wrap:anywhere]">
                  {caseData.title}
                </h1>
                <p className="mt-2 max-w-2xl text-sm text-slate">
                  {caseData.description || "No description"}
                </p>
                <p className="mt-2 text-xs text-muted">
                  {caseData.document_count} documents · Opened{" "}
                  {formatDate(caseData.created_at)}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Link href="/research" className="rounded-md border border-line bg-white px-4 py-2 text-sm font-semibold text-ink hover:border-accent">
                  Legal research
                </Link>
                <button
                  type="button"
                  onClick={() => setChatOpen(true)}
                  className="rounded-md border border-line bg-white px-4 py-2 text-sm font-semibold text-ink hover:border-accent"
                >
                  Case Q&amp;A
                </button>
                <Link
                  href={`/cases/${caseId}/upload`}
                  className="rounded-md border border-line bg-white px-4 py-2 text-sm font-semibold text-ink hover:border-accent"
                >
                  Upload documents
                </Link>
                <button
                  type="button"
                  disabled={extracting || docs.length === 0}
                  onClick={() => runExtraction(false)}
                  className="rounded-md bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent-hover disabled:opacity-50"
                >
                  {extracting ? "Extracting…" : "Run extraction"}
                </button>
              </div>
            </div>

            {extractNote && (
              <p className="mt-4 text-sm text-accent">{extractNote}</p>
            )}

            <section className="mt-8 border border-line bg-white p-6">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-ink">Documents</h2>
                  <p className="mt-1 text-sm text-muted">
                    {docs.length === 0
                      ? "No files yet. Upload PDFs, DOCX, or images to start building this case."
                      : `${docs.length} file${docs.length === 1 ? "" : "s"} · ${unextracted} pending extraction`}
                  </p>
                </div>
                {docs.some((d) => d.extracted) && (
                  <button
                    type="button"
                    disabled={extracting}
                    onClick={() => runExtraction(true)}
                    className="text-sm text-muted underline-offset-2 hover:text-accent hover:underline disabled:opacity-50"
                  >
                    Re-run all
                  </button>
                )}
              </div>
              {docs.length > 0 && (
                <ul className="mt-4 divide-y divide-line border border-line">
                  {docs.map((doc) => (
                    <li
                      key={doc.id}
                      className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm"
                    >
                      <span className="min-w-0 [overflow-wrap:anywhere] text-ink">{doc.original_name}</span>
                      <span
                        className={
                          doc.extracted
                            ? "text-xs font-medium text-accent"
                            : "text-xs font-medium text-muted"
                        }
                      >
                        {doc.extracted ? "Extracted" : "Pending"}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="mt-10 space-y-6">
              <div>
                <h2 className="text-lg font-semibold text-ink">Document intelligence</h2>
                <p className="mt-1 text-sm text-muted">
                  OCR, parties, timeline, and entity graph for this case.
                </p>
              </div>
              <div className="grid items-start gap-6 lg:grid-cols-2">
                <div className="min-w-0 space-y-6">
                  <EntitiesPanel entities={entities} />
                  <KnowledgeGraph graph={graph} />
                </div>
                <TimelineView timeline={timeline} />
              </div>
            </section>

            <section className="mt-10 space-y-6">
              <div>
                <h2 className="text-lg font-semibold text-ink">Analysis</h2>
                <p className="mt-1 text-sm text-muted">
                  Contradiction flags, similar matters, and case-grounded questions.
                </p>
              </div>
              <ContradictionPanel
                flags={flags}
                scanning={scanning}
                notice={scanNotice}
                onScan={runContradictionScan}
                onUpdate={updateContradiction}
              />
              <CaseSimilarityView
                result={similarity}
                computing={computingSimilarity}
                onCompute={runSimilarity}
              />
            </section>

            <section className="mt-10 space-y-6">
              <div>
                <h2 className="text-lg font-semibold text-ink">Evidence integrity</h2>
                <p className="mt-1 text-sm text-muted">
                  SHA-256 chain of custody, tamper verification, transfers, and Section 65B certificates.
                </p>
              </div>
              <EvidenceIntegrityPanel
                summary={integritySummary}
                chainStatus={chainStatus}
                onVerify={async (docId) => {
                  const res = await api.verifyEvidence(docId);
                  if (caseId) await loadIntegrity(caseId);
                  return res;
                }}
                onVerifyAll={async () => {
                  if (!caseId) return;
                  for (const doc of docs) {
                    await api.verifyEvidence(doc.id);
                  }
                  await loadIntegrity(caseId);
                }}
                onLoadAuditTrail={(docId) => api.getAuditTrail(docId)}
                onLoadCertificate={async (docId) => {
                  const cert = await api.getEvidenceCertificate(docId);
                  if (caseId) await loadIntegrity(caseId);
                  return cert;
                }}
                onDownloadCertificatePdf={async (docId) => {
                  const { blob, filename } = await api.downloadEvidenceCertificatePdf(docId);
                  const url = URL.createObjectURL(blob);
                  const anchor = document.createElement("a");
                  anchor.href = url;
                  anchor.download = filename || `casecrypt-65b-${docId.slice(0, 8)}.pdf`;
                  anchor.click();
                  URL.revokeObjectURL(url);
                  if (caseId) await loadIntegrity(caseId);
                }}
                onRecordTransfer={async (docId: string, payload: TransferPayload) => {
                  await api.recordEvidenceTransfer(docId, payload);
                  if (caseId) await loadIntegrity(caseId);
                }}
                onDownloadDocument={async (docId: string, originalName: string) => {
                  if (!caseId) return;
                  const { blob, filename } = await api.downloadDocument(caseId, docId);
                  const url = URL.createObjectURL(blob);
                  const anchor = document.createElement("a");
                  anchor.href = url;
                  anchor.download = filename || originalName;
                  anchor.click();
                  URL.revokeObjectURL(url);
                  await loadIntegrity(caseId);
                }}
              />
            </section>
          </>
        )}
      </main>

      <CaseChatDrawer
        open={chatOpen}
        onClose={() => setChatOpen(false)}
        asking={asking}
        onLoadHistory={caseId ? () => api.getCaseChatHistory(caseId) : undefined}
        onClearHistory={
          caseId
            ? async () => {
                await api.clearCaseChatHistory(caseId);
              }
            : undefined
        }
        onAsk={async (question) => {
          if (!caseId) throw new Error("Missing case");
          setAsking(true);
          try {
            const response = await api.caseChat(caseId, question);
            await loadIntegrity(caseId);
            return response;
          } finally {
            setAsking(false);
          }
        }}
      />
    </>
  );
}
