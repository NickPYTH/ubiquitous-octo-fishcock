import {Alert, Box, Button, Chip, Stack, Typography} from "@mui/material";
import {DataGrid, GridColDef, GridRenderCellParams} from "@mui/x-data-grid";
import {ruRU} from "@mui/x-data-grid/locales";
import dayjs from "dayjs";
import {useEffect, useState} from "react";
import {ragApi, RagAnalysisListItem} from "entities/rag";
import {errorDetail} from "shared/api/errorText";
import {mediaUrl} from "shared/config/mediaUrl";

type SourceFile = {
    id: number;
    title: string;
    original_name: string;
    url: string;
};

const DOC_STATUS: Record<string, string> = {
    pending: "в очереди",
    processing: "индексация",
    ready: "готов",
    failed: "ошибка",
};

const JOB_STATUS: Record<string, string> = {
    pending: "в очереди",
    running: "идёт анализ",
    done: "готово",
    failed: "ошибка",
};

const gridLocale = ruRU.components.MuiDataGrid.defaultProps.localeText;

function statusColor(status: string): "success" | "warning" | "error" | "info" | "default" {
    if (status === "done" || status === "FULFILLED" || status === "ready") return "success";
    if (status === "PARTIAL" || status === "running" || status === "processing") return "warning";
    if (status === "N/A" || status === "pending") return "info";
    if (status === "failed" || status === "GAP") return "error";
    return "default";
}

function StatusChip({status, labels}: {status: string; labels: Record<string, string>}) {
    return <Chip size="small" color={statusColor(status)} label={labels[status] ?? status}/>;
}

function countOf(row: RagAnalysisListItem, key: string): number {
    return Number(row.summary?.[key] ?? 0);
}

const analysisColumns: GridColDef<RagAnalysisListItem>[] = [
    {field: "id", headerName: "№", width: 70},
    {field: "target_name", headerName: "Документ", flex: 1.4, minWidth: 220},
    {
        field: "status",
        headerName: "Статус",
        width: 140,
        renderCell: (params: GridRenderCellParams<RagAnalysisListItem, string>) => (
            <StatusChip status={params.value ?? ""} labels={JOB_STATUS}/>
        ),
    },
    {field: "gap", headerName: "Не подтверждено", width: 160, type: "number", valueGetter: (_value, row) => countOf(row, "GAP")},
    {field: "partial", headerName: "Частично", width: 110, type: "number", valueGetter: (_value, row) => countOf(row, "PARTIAL")},
    {field: "fulfilled", headerName: "Покрыто", width: 110, type: "number", valueGetter: (_value, row) => countOf(row, "FULFILLED")},
    {field: "na", headerName: "Не применяется", width: 150, type: "number", valueGetter: (_value, row) => countOf(row, "N/A")},
    {
        field: "updated_at",
        headerName: "Обновлён",
        width: 160,
        valueFormatter: (value) => value ? dayjs(String(value)).format("DD.MM.YYYY HH:mm") : "",
    },
    {
        field: "note",
        headerName: "Заметка",
        flex: 1,
        minWidth: 180,
        valueGetter: (_value, row) => row.error || row.early_reason || "",
    },
];

export const RagAnalysisPanel = ({documents}: {auditId: number; documents: SourceFile[]}) => {
    const [watchList, setWatchList] = useState(true);
    const {data: analyses, isLoading} = ragApi.useListAnalysesQuery(undefined, {pollingInterval: watchList ? 5000 : 0});
    const [watchReference, setWatchReference] = useState(true);
    const {data: references} = ragApi.useListDocumentsQuery("reference", {pollingInterval: watchReference ? 5000 : 0});
    const [startAnalysis, {isLoading: starting}] = ragApi.useStartAnalysisMutation();
    const [error, setError] = useState("");

    const reference = (references ?? []).find((item) => !item.original_name.toLowerCase().endsWith(".json")) ?? references?.[0];
    const referenceReady = reference?.status === "ready";

    useEffect(() => {
        setWatchList((analyses ?? []).some((item) => item.status === "pending" || item.status === "running"));
    }, [analyses]);

    useEffect(() => {
        setWatchReference(!reference || reference.status === "pending" || reference.status === "processing");
    }, [reference]);

    const run = async () => {
        setError("");
        try {
            for (const document of documents) {
                const address = mediaUrl(document.url);
                if (!address) {
                    throw new Error(`Нет файла «${document.title}»`);
                }
                const response = await fetch(address, {credentials: "include"});
                if (!response.ok) {
                    throw new Error(`Не удалось прочитать «${document.original_name}»`);
                }
                const blob = await response.blob();
                const file = new File([blob], document.original_name || document.title);
                await startAnalysis(file).unwrap();
            }
            setWatchList(true);
        } catch (caught) {
            setError(errorDetail(caught, caught instanceof Error ? caught.message : "Не удалось запустить анализ"));
        }
    };

    return (
        <Stack spacing={2} sx={{height: "100%", minHeight: 0}}>
            <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap" alignItems="center">
                <Button variant="contained" disabled={!documents.length || !referenceReady || starting} onClick={() => void run()}>
                    {starting ? "Запуск…" : "Запустить анализ"}
                </Button>
                <Chip
                    label={`Эталон: ${reference ? (DOC_STATUS[reference.status] ?? reference.status) : "не загружен"}${reference?.chunk_count ? `, фрагментов ${reference.chunk_count}` : ""}`}
                />
            </Stack>
            {reference?.error && <Alert severity="error">{reference.error}</Alert>}
            {!reference && <Alert severity="info">Сначала загрузите эталон приказа и дождитесь статуса «готов».</Alert>}
            {error && <Alert severity="error">{error}</Alert>}
            <Typography variant="body2" color="text.secondary">
                Каждая строка: один анализ документа. Нажмите строку, чтобы открыть разбор в новой вкладке.
            </Typography>
            <Box sx={{flex: 1, minHeight: 0, width: "100%"}}>
                <DataGrid
                    rows={analyses ?? []}
                    columns={analysisColumns}
                    loading={isLoading}
                    localeText={gridLocale}
                    showToolbar
                    disableRowSelectionOnClick
                    pageSizeOptions={[10, 25, 50]}
                    initialState={{pagination: {paginationModel: {pageSize: 10, page: 0}}}}
                    onRowClick={(params) => window.open(`/analyses/${params.id}`, "_blank", "noopener,noreferrer")}
                    sx={{"& .MuiDataGrid-row": {cursor: "pointer"}}}
                />
            </Box>
        </Stack>
    );
};
