import {createApi} from "@reduxjs/toolkit/query/react";
import {baseQueryWithReauth} from "entities/session/api/baseQueryWithReauth";
import {AnalyzeUpload, RagAnalysis, RagAnalysisListItem, RagChatMessage, RagChunk, RagDocument} from "../model/types";

export const ragApi = createApi({
    reducerPath: "ragApi",
    baseQuery: baseQueryWithReauth,
    tagTypes: ["RagAnalysis", "RagChat"],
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
        listChat: build.query<RagChatMessage[], number>({
            query: (id) => `rag/analyze/${id}/chat`,
            providesTags: (_result, _error, id) => [{type: "RagChat", id}],
        }),
        sendChat: build.mutation<RagChatMessage[], {id: number; message: string}>({
            query: ({id, message}) => ({
                url: `rag/analyze/${id}/chat`,
                method: "POST",
                body: {message},
            }),
            async onQueryStarted({id, message}, {dispatch, queryFulfilled}) {
                const patch = dispatch(ragApi.util.updateQueryData("listChat", id, (draft) => {
                    draft.push({
                        id: -Date.now(),
                        role: "user",
                        content: message,
                        created_at: new Date().toISOString(),
                    });
                }));
                try {
                    const {data} = await queryFulfilled;
                    dispatch(ragApi.util.updateQueryData("listChat", id, () => data));
                } catch {
                    patch.undo();
                }
            },
        }),
    }),
});
