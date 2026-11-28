import {createApi} from "@reduxjs/toolkit/query/react";
import {baseQueryWithReauth} from "entities/session/api/baseQueryWithReauth";
import {AuditDetail, AuditDocument, AuditReport, AuditSummary, Finding, FindingStatus, RequirementItem} from "../model/types";

export const auditApi = createApi({
    reducerPath: "auditApi",
    baseQuery: baseQueryWithReauth,
    tagTypes: ["Audit", "AuditDetail", "Requirement"],
    endpoints: (build) => ({
        listAudits: build.query<AuditSummary[], void>({
            query: () => "audits",
            providesTags: ["Audit"],
        }),
        createAudit: build.mutation<AuditSummary, {name: string; description: string}>({
            query: (body) => ({url: "audits", method: "POST", body}),
            invalidatesTags: ["Audit"],
        }),
        getAudit: build.query<AuditDetail, number>({
            query: (id) => `audits/${id}`,
            providesTags: (_result, _error, id) => [{type: "AuditDetail", id}],
        }),
        deleteAudit: build.mutation<{detail: string}, number>({
            query: (id) => ({url: `audits/${id}`, method: "DELETE"}),
            invalidatesTags: ["Audit"],
        }),
        uploadDocument: build.mutation<AuditDocument, {auditId: number; file: File; title: string}>({
            query: ({auditId, file, title}) => {
                const body = new FormData();
                body.append("file", file);
                body.append("title", title);
                return {url: `audits/${auditId}/documents`, method: "POST", body};
            },
            invalidatesTags: (_result, _error, {auditId}) => [{type: "AuditDetail", id: auditId}],
        }),
        deleteDocument: build.mutation<{detail: string}, {auditId: number; documentId: number}>({
            query: ({auditId, documentId}) => ({url: `audits/${auditId}/documents/${documentId}`, method: "DELETE"}),
            invalidatesTags: (_result, _error, {auditId}) => [{type: "AuditDetail", id: auditId}],
        }),
        updateFinding: build.mutation<Finding, {auditId: number; findingId: number; status: FindingStatus; quote: string; comment: string}>({
            query: ({auditId, findingId, status, quote, comment}) => ({
                url: `audits/${auditId}/findings/${findingId}`,
                method: "PATCH",
                body: {status, quote, comment},
            }),
            invalidatesTags: (_result, _error, {auditId}) => ["Audit", {type: "AuditDetail", id: auditId}],
        }),
        getReport: build.query<AuditReport, number>({
            query: (id) => `audits/${id}/report`,
            providesTags: (_result, _error, id) => [{type: "AuditDetail", id}],
        }),
        listRequirements: build.query<RequirementItem[], string>({
            query: (q) => ({url: "requirements", params: q ? {q} : {}}),
            providesTags: ["Requirement"],
        }),
    }),
});
