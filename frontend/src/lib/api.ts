import type {
  AuditTrail,
  Case,
  CaseChatHistoryItem,
  CaseChatResponse,
  CaseIntegritySummary,
  ChainStatus,
  Contradiction,
  ContradictionJob,
  ContradictionStatus,
  CorpusStatus,
  CustodyEvent,
  DetectContradictionsResponse,
  EvidenceCertificate,
  ResearchAct,
  ResearchAnswer,
  CaseCreatePayload,
  CaseDocument,
  CaseEntities,
  CaseUpdatePayload,
  ExtractResponse,
  KnowledgeGraph,
  SimilarityResult,
  Timeline,
  TokenResponse,
  TransferPayload,
  User,
  VerifyResult,
} from "@/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("cc_token");
}

export function setAuth(token: string, user: User) {
  localStorage.setItem("cc_token", token);
  localStorage.setItem("cc_user", JSON.stringify(user));
  window.dispatchEvent(new Event("cc-auth"));
}

export function clearAuth() {
  localStorage.removeItem("cc_token");
  localStorage.removeItem("cc_user");
  window.dispatchEvent(new Event("cc-auth"));
}

export function getStoredUser(): User | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem("cc_user");
  if (!raw) return null;
  try {
    return JSON.parse(raw) as User;
  } catch {
    return null;
  }
}

export function subscribeAuth(listener: () => void) {
  window.addEventListener("storage", listener);
  window.addEventListener("cc-auth", listener);
  return () => {
    window.removeEventListener("storage", listener);
    window.removeEventListener("cc-auth", listener);
  };
}

export function getAuthSnapshot(): string | null {
  if (!isAuthenticated()) return null;
  return localStorage.getItem("cc_user") || "";
}

export function isAuthenticated(): boolean {
  return !!getToken();
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  auth = true,
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (auth) {
    const token = getToken();
    if (token) headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_URL}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      detail = body.detail || detail;
      if (Array.isArray(detail)) {
        detail = detail.map((d: { msg?: string }) => d.msg || String(d)).join(", ");
      }
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

async function requestBlob(path: string, options: RequestInit = {}): Promise<{ blob: Blob; filename: string | null }> {
  const headers = new Headers(options.headers || {});
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const res = await fetch(`${API_URL}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, detail);
  }
  const disposition = res.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  return {
    blob: await res.blob(),
    filename: match ? match[1] : null,
  };
}

export const api = {
  corpusStatus: () => request<CorpusStatus>("/api/corpus/status"),
  research: (question: string, act?: ResearchAct) =>
    request<ResearchAnswer>("/api/query", {
      method: "POST", body: JSON.stringify({question, act: act || null, top_k: 5}),
    }),

  register: (name: string, email: string, password: string) =>
    request<TokenResponse>(
      "/api/auth/register",
      { method: "POST", body: JSON.stringify({ name, email, password }) },
      false,
    ),

  login: (email: string, password: string) =>
    request<TokenResponse>(
      "/api/auth/login",
      { method: "POST", body: JSON.stringify({ email, password }) },
      false,
    ),

  me: () => request<User>("/api/auth/me"),

  listCases: () => request<Case[]>("/api/cases"),

  getCase: (id: string) => request<Case>(`/api/cases/${id}`),

  createCase: (payload: CaseCreatePayload) =>
    request<Case>("/api/cases", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateCase: (id: string, payload: CaseUpdatePayload) =>
    request<Case>(`/api/cases/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteCase: (id: string) =>
    request<{ status: string }>(`/api/cases/${id}`, { method: "DELETE" }),

  listDocuments: (caseId: string) =>
    request<CaseDocument[]>(`/api/cases/${caseId}/documents`),

  uploadDocuments: (caseId: string, files: File[]) => {
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    return request<CaseDocument[]>(`/api/cases/${caseId}/upload`, {
      method: "POST",
      body: form,
    });
  },

  deleteDocument: (caseId: string, docId: string) =>
    request<{ status: string }>(`/api/cases/${caseId}/documents/${docId}`, {
      method: "DELETE",
    }),

  extractCase: (caseId: string, force = false) =>
    request<ExtractResponse>(
      `/api/cases/${caseId}/extract${force ? "?force=true" : ""}`,
      { method: "POST" },
    ),

  getTimeline: (caseId: string) =>
    request<Timeline>(`/api/cases/${caseId}/timeline`),

  getEntities: (caseId: string) =>
    request<CaseEntities>(`/api/cases/${caseId}/entities`),

  getKnowledgeGraph: (caseId: string) =>
    request<KnowledgeGraph>(`/api/cases/${caseId}/knowledge-graph`),

  detectContradictions: (caseId: string) =>
    request<DetectContradictionsResponse>(
      `/api/cases/${caseId}/contradictions/detect`,
      { method: "POST" },
    ),

  listContradictions: (caseId: string, status?: ContradictionStatus) =>
    request<Contradiction[]>(
      `/api/cases/${caseId}/contradictions${status ? `?status=${status}` : ""}`,
    ),

  updateContradiction: (
    caseId: string,
    flagId: string,
    status: ContradictionStatus,
    lawyer_notes?: string,
  ) =>
    request<Contradiction>(`/api/cases/${caseId}/contradictions/${flagId}`, {
      method: "PATCH",
      body: JSON.stringify({ status, lawyer_notes }),
    }),

  computeSimilarity: (caseId: string) =>
    request<SimilarityResult>(`/api/cases/${caseId}/similarity`, {
      method: "POST",
    }),

  getSimilarity: (caseId: string) =>
    request<SimilarityResult>(`/api/cases/${caseId}/similarity`),

  caseChat: (caseId: string, question: string) =>
    request<CaseChatResponse>(`/api/cases/${caseId}/chat`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),

  getCaseChatHistory: (caseId: string) =>
    request<CaseChatHistoryItem[]>(`/api/cases/${caseId}/chat`),

  clearCaseChatHistory: (caseId: string) =>
    request<{ status: string; case_id: string }>(`/api/cases/${caseId}/chat`, {
      method: "DELETE",
    }),

  startContradictionJob: (caseId: string) =>
    request<ContradictionJob>(`/api/cases/${caseId}/contradictions/jobs`, {
      method: "POST",
    }),

  getContradictionJob: (caseId: string, jobId: string) =>
    request<ContradictionJob>(`/api/cases/${caseId}/contradictions/jobs/${jobId}`),

  getChainStatus: () => request<ChainStatus>("/api/blockchain/chain-status"),

  getCaseIntegritySummary: (caseId: string) =>
    request<CaseIntegritySummary>(`/api/cases/${caseId}/integrity-summary`),

  verifyEvidence: (docId: string) =>
    request<VerifyResult>(`/api/evidence/${docId}/verify`, { method: "POST" }),

  getAuditTrail: (docId: string) =>
    request<AuditTrail>(`/api/evidence/${docId}/audit-trail`),

  getEvidenceCertificate: (docId: string) =>
    request<EvidenceCertificate>(`/api/evidence/${docId}/certificate?format=json`),

  downloadEvidenceCertificatePdf: (docId: string) =>
    requestBlob(`/api/evidence/${docId}/certificate?format=pdf`),

  recordEvidenceTransfer: (docId: string, payload: TransferPayload) =>
    request<CustodyEvent>(`/api/evidence/${docId}/transfer`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  downloadDocument: (caseId: string, docId: string) =>
    requestBlob(`/api/cases/${caseId}/documents/${docId}/download`),
};
