export type CaseType = "criminal" | "civil" | "contract" | "other";

export interface User {
  id: string;
  name: string;
  email: string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Case {
  id: string;
  title: string;
  description: string;
  case_type: CaseType;
  owner_id: string;
  document_count: number;
  created_at: string;
  updated_at: string;
}

export interface CaseCreatePayload {
  title: string;
  description?: string;
  case_type: CaseType;
}

export interface CaseUpdatePayload {
  title?: string;
  description?: string;
  case_type?: CaseType;
}

export interface CaseDocument {
  id: string;
  case_id: string;
  filename: string;
  original_name: string;
  file_type: "pdf" | "docx" | "jpg" | "jpeg" | "png" | string;
  file_size: number;
  sha256: string;
  uploaded_at: string;
  extracted: boolean;
}

export interface Parties {
  petitioner: string[];
  respondent: string[];
  counsel: string[];
}

export interface DateMention {
  date: string;
  event: string;
}

export interface CitedProvision {
  act: string;
  section: string;
  description: string;
}

export interface SpacyEntity {
  label: string;
  text: string;
}

export interface ExtractedEvent {
  date?: string | null;
  description: string;
  type: "filing" | "hearing" | "judgment" | "incident" | "other" | string;
  page_number?: number | null;
}

export interface ExtractionResult {
  id: string;
  document_id: string;
  case_id: string;
  source_document: string;
  parties: Parties;
  dates: DateMention[];
  events: ExtractedEvent[];
  claims: string[];
  cited_provisions: CitedProvision[];
  spacy_entities: SpacyEntity[];
  extracted_at: string;
  ocr_used: boolean;
  extraction_method: string;
  text_preview: string;
}

export interface ExtractResponse {
  case_id: string;
  processed: number;
  skipped: number;
  failed: string[];
  extractions: ExtractionResult[];
}

export interface TimelineEvent {
  date?: string | null;
  description: string;
  type: string;
  source_document: string;
  document_id: string;
  document_type: string;
  page_number?: number | null;
}

export interface Timeline {
  case_id: string;
  events: TimelineEvent[];
  last_updated?: string | null;
}

export interface CaseEntities {
  case_id: string;
  parties: Parties;
  dates: DateMention[];
  claims: string[];
  cited_provisions: CitedProvision[];
  spacy_entities: SpacyEntity[];
  document_count_extracted: number;
  extraction_methods?: string[];
}

export interface GraphNode {
  id: string;
  label: string;
  group: string;
}

export interface GraphLink {
  source: string;
  target: string;
  label: string;
}

export interface KnowledgeGraph {
  case_id: string;
  nodes: GraphNode[];
  links: GraphLink[];
}

export type ResearchAct = 'IPC' | 'CrPC' | 'Constitution' | 'Evidence Act' | 'IT Act' | 'BNS' | 'BNSS' | 'BSA';
export interface ResearchSource {
  id: string;
  act: string;
  section: string;
  title: string;
  text: string;
  url: string;
  page: number;
  score: number;
  historical: boolean;
}
export interface ResearchAnswer {
  answer: string;
  sources: ResearchSource[];
  confidence: 'high' | 'medium' | 'low';
  retrieved_chunks: number;
  generation_mode: 'openai' | 'extractive' | 'unavailable';
  retrieval_mode: string;
  notice: string;
}
export interface CorpusStatus {
  seeded: boolean;
  complete: boolean;
  total_chunks: number;
  acts: {act: ResearchAct; chunks: number; sections: number; historical: boolean; source_url: string}[];
  seeded_at: string | null;
  embedding_model: string;
  generation_available: boolean;
  notice: string;
}

export type ContradictionType = "temporal" | "factual" | "numerical" | "testimonial";
export type ContradictionStatus = "pending" | "reviewed" | "dismissed";
export type ConfidenceLevel = "high" | "medium" | "low";

export interface StatementRef {
  document_id: string;
  document_name: string;
  page?: number | null;
  text: string;
}

export interface Contradiction {
  id: string;
  case_id: string;
  type: ContradictionType;
  confidence: ConfidenceLevel;
  nli_score: number;
  statement_a: StatementRef;
  statement_b: StatementRef;
  explanation: string;
  status: ContradictionStatus;
  lawyer_notes?: string | null;
  detection_method: string;
  created_at: string;
  updated_at: string;
}

export interface DetectContradictionsResponse {
  case_id: string;
  status: string;
  contradictions_found: number;
  pairs_evaluated: number;
  scan_duration_ms: number;
  detection_method: string;
  notice: string;
}

export interface SimilarityMatch {
  benchmark_case_id: string;
  case_title: string;
  combined_score: number;
  lexical_score: number;
  semantic_score: number;
  shared_sections: string[];
  summary_overlap: string;
  source: string;
}

export interface SimilarityResult {
  case_id: string;
  matches: SimilarityMatch[];
  computed_at?: string | null;
  notice: string;
  status?: string;
  candidates_scored?: number;
}

export interface CaseChatCitation {
  document_id: string;
  document_name: string;
  page?: number | null;
  quote: string;
  score: number;
}

export interface CaseChatResponse {
  id?: string | null;
  case_id: string;
  question: string;
  answer: string;
  citations: CaseChatCitation[];
  generation_mode: "openai" | "extractive" | "unavailable";
  notice: string;
  created_at?: string | null;
}

export interface CaseChatHistoryItem {
  id: string;
  case_id: string;
  question: string;
  answer: string;
  citations: CaseChatCitation[];
  generation_mode: "openai" | "extractive" | "unavailable";
  notice: string;
  created_at: string;
}

export interface ContradictionJob {
  job_id: string;
  case_id: string;
  status: "queued" | "running" | "completed" | "failed";
  created_at: string;
  started_at?: string | null;
  completed_at?: string | null;
  result?: DetectContradictionsResponse | null;
  error?: string | null;
}

export type CustodyAction =
  | "UPLOAD"
  | "ACCESS"
  | "VERIFY"
  | "TRANSFER"
  | "EXPORT"
  | "GENESIS";

export type IntegrityStatus = "INTACT" | "TAMPERED" | "UNVERIFIED" | "MISSING";

export interface CustodyEvent {
  tx_id: string;
  block_index: number;
  doc_id: string;
  case_id: string;
  file_hash: string;
  action: CustodyAction | string;
  performed_by: string;
  client_ip?: string | null;
  timestamp: string;
  details?: Record<string, unknown> | null;
  tx_hash: string;
}

export interface AuditTrail {
  doc_id: string;
  total_events: number;
  events: CustodyEvent[];
  chain_valid: boolean;
}

export interface VerifyResult {
  doc_id: string;
  filename: string;
  status: IntegrityStatus;
  genesis_hash: string;
  verified_hash: string;
  last_verified_at: string;
  chain_valid: boolean;
  tamper_detected: boolean;
  notice: string;
}

export interface DocumentIntegrity {
  doc_id: string;
  filename: string;
  status: IntegrityStatus;
  genesis_hash?: string | null;
  last_action?: string | null;
  last_event_at?: string | null;
  event_count: number;
}

export interface CaseIntegritySummary {
  case_id: string;
  total_documents: number;
  intact: number;
  tampered: number;
  unverified: number;
  missing: number;
  chain_valid: boolean;
  documents: DocumentIntegrity[];
  notice: string;
}

export interface ChainStatus {
  valid: boolean;
  block_count: number;
  event_count: number;
  genesis_hash?: string | null;
  tip_hash?: string | null;
  notice: string;
}

export interface EvidenceCertificate {
  certificate_id: string;
  generated_at: string;
  act_reference: string;
  case_id: string;
  case_title: string;
  document: {
    doc_id: string;
    original_name: string;
    file_type: string;
    file_size: number;
    stored_filename: string;
    sha256_at_upload_record: string;
  };
  cryptographic_proof: {
    algorithm: string;
    genesis_file_hash?: string | null;
    upload_tx_id?: string | null;
    upload_block_index?: number | null;
    upload_timestamp?: string | null;
    ledger_chain_valid: boolean;
    ledger_tip_hash?: string | null;
    ledger_block_count?: number | null;
  };
  chain_of_custody: CustodyEvent[];
  system_certification: {
    system: string;
    statement: string;
    generated_by: string;
    limitations: string[];
  };
  notice: string;
}

export interface TransferPayload {
  recipient: string;
  reason: string;
  notes?: string;
}
