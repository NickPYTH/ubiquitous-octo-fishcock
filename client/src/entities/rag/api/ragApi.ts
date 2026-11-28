import {createApi} from "@reduxjs/toolkit/query/react";
import {baseQueryWithReauth} from "entities/session/api/baseQueryWithReauth";
import {AnalyzeUpload, RagAnalysis, RagAnalysisListItem, RagChunk, RagDocument} from "../model/types";

export const ragApi = createApi({
    reducerPath: "ragApi",
    baseQuery: baseQueryWithReauth,
    tagTypes: ["RagAnalysis"],
    endpoints: (build) => ({
        listAnalyses: build.query<RagAnalysisListItem[], void>({
            query: () => "rag/analyze",
            providesTags: ["RagAnalysis"],
        }),
        listDocuments: build.query<RagDocument[], "reference" | "target" | void>({
            query: (kind) => ({url: "rag/documents", params: kind ? {kind} : {}}),
        }),
        startAnalysis: build.mutation<AnalyzeUpload, File>({
            query: (file) => {
                const body = new FormData();
                body.append("file", file, file.name);
                return {url: "rag/analyze", method: "POST", body};
            },
            invalidatesTags: ["RagAnalysis"],
        }),
        listChunks: build.query<RagChunk[], number>({
            query: (documentId) => `rag/documents/${documentId}/chunks`,
        }),
        getAnalysis: build.query<RagAnalysis, number>({
            query: (id) => `rag/analyze/${id}`,
            providesTags: (_result, _error, id) => [{type: "RagAnalysis", id}],
        }),
    }),
});
