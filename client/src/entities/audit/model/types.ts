export type FindingStatus =
    | "not_assessed"
    | "compliant"
    | "partial"
    | "non_compliant"
    | "not_found";

export const STATUS_LABEL: Record<FindingStatus, string> = {
    not_assessed: "Не оценено",
    compliant: "Соответствует",
    partial: "Частично",
    non_compliant: "Не соответствует",
    not_found: "Не найдено",
};

export const GAP_STATUSES: FindingStatus[] = ["partial", "non_compliant", "not_found"];

export type AuditSummary = {
    id: number;
    name: string;
    description: string;
    created_at: string;
    owner_username: string;
    documents_count: number;
    requirements_total: number;
    gaps: number;
};

export type AuditDocument = {
    id: number;
    title: string;
    original_name: string;
    url: string;
    size: number;
    has_text: boolean;
    uploaded_by: string;
    uploaded_at: string;
};

export type Finding = {
    id: number;
    code: string;
    section: string;
    text: string;
    status: FindingStatus;
    quote: string;
    comment: string;
};

export type AuditDetail = {
    id: number;
    name: string;
    description: string;
    created_at: string;
    documents: AuditDocument[];
    findings: Finding[];
};

export type RequirementItem = {
    code: string;
    section: string;
    text: string;
};

export type AuditReport = {
    total: number;
    not_assessed: number;
    compliant: number;
    partial: number;
    non_compliant: number;
    not_found: number;
    gaps: Array<Pick<Finding, "code" | "section" | "text" | "status" | "quote" | "comment">>;
};
