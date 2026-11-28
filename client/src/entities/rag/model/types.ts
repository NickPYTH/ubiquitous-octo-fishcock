export type RagChunk = {
    ordinal: number;
    section_path: string;
    text: string;
};

export type RagDocument = {
    id: number;
    kind: string;
    title: string;
    original_name: string;
    status: string;
    error: string;
    chunk_count: number;
    pages_done: number;
    pages_total: number;
};

export type RagEvidence = {
    text?: string;
    score?: number;
    chunk_ordinal?: number;
};

export type RagFinding = {
    req_id?: string | null;
    requirement: string;
    status: string;
    rationale: string;
    remediation?: string;
    evidence?: RagEvidence[] | null;
};

export type RagReport = {
    summary?: Record<string, number>;
    findings?: RagFinding[];
    gaps?: RagFinding[];
    early_exit?: boolean;
    early_reason?: string;
};

export type RagAnalysisListItem = {
    id: number;
    status: string;
    error: string;
    target_id: number;
    target_name: string;
    reference_id: number | null;
    summary: Record<string, number>;
    early_exit: boolean;
    early_reason: string;
    created_at: string;
    updated_at: string;
};

export type RagAnalysis = {
    id: number;
    status: string;
    error: string;
    target_id: number;
    target_name?: string;
    reference_id: number | null;
    report: RagReport;
};

export type AnalyzeUpload = {
    detail: string;
    document: RagDocument;
    analysis: RagAnalysis;
};

export type RagChatMessage = {
    id: number;
    role: "user" | "assistant" | string;
    content: string;
    created_at: string;
};
