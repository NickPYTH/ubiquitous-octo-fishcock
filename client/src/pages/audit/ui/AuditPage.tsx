import {Alert, Box, Button, Stack, Tab, Tabs, TextField, Typography} from "@mui/material";
import {DataGrid, GridColDef} from "@mui/x-data-grid";
import {ruRU} from "@mui/x-data-grid/locales";
import dayjs from "dayjs";
import {useState} from "react";
import {Link, useParams} from "react-router-dom";
import {auditApi, AuditDocument} from "entities/audit";
import {errorDetail} from "shared/api/errorText";
import {mediaUrl} from "shared/config/mediaUrl";
import {RagAnalysisPanel} from "./RagAnalysisPanel";

function textLabel(row: AuditDocument): string {
    if (row.has_text) {
        return "Извлечён";
    }
    if (row.original_name.toLowerCase().endsWith(".pdf")) {
        return "Не извлечён. Текст PDF будет извлечён при запуске анализа этого файла";
    }
    return "Не извлечён";
}

const columns: GridColDef<AuditDocument>[] = [
    {field: "title", headerName: "Название", flex: 1, minWidth: 180},
    {field: "original_name", headerName: "Файл", flex: 1, minWidth: 180},
    {field: "uploaded_by", headerName: "Загрузил", width: 150},
    {
        field: "uploaded_at",
        headerName: "Загружен",
        width: 170,
        valueFormatter: (value) => value ? dayjs(String(value)).format("DD.MM.YYYY HH:mm") : "",
    },
    {field: "text", headerName: "Текст", flex: 1.2, minWidth: 280, valueGetter: (_value, row) => textLabel(row)},
];

export const AuditPage = () => {
    const params = useParams();
    const auditId = Number(params.auditId);
    const {data, isLoading, error} = auditApi.useGetAuditQuery(auditId, {skip: !auditId});
    const [uploadDocument, {isLoading: uploading}] = auditApi.useUploadDocumentMutation();
    const [deleteDocument] = auditApi.useDeleteDocumentMutation();
    const [title, setTitle] = useState("");
    const [uploadError, setUploadError] = useState("");
    const [tab, setTab] = useState("documents");

    if (!auditId || error || (!isLoading && !data)) {
        return (
            <Stack spacing={2}>
                <Typography variant="h5">Проверка не найдена</Typography>
                <Button component={Link} to="/">К списку</Button>
            </Stack>
        );
    }
    if (isLoading || !data) {
        return <Typography>Загрузка…</Typography>;
    }

    const onFile = async (file: File) => {
        setUploadError("");
        const extension = file.name.split(".").pop()?.toLowerCase();
        if (extension !== "pdf" && extension !== "docx") {
            setUploadError("Нужен файл PDF или DOCX");
            return;
        }
        if (file.size > 20 * 1024 * 1024) {
            setUploadError("Файл больше 20 МБ");
            return;
        }
        try {
            await uploadDocument({auditId, file, title}).unwrap();
            setTitle("");
        } catch (caught) {
            setUploadError(errorDetail(caught, "Не удалось загрузить документ"));
        }
    };

    return (
        <Stack spacing={2} sx={{height: "100%", minHeight: 0}}>
            <Box>
                <Typography variant="h5">{data.name}</Typography>
                <Typography color="text.secondary">{data.description || "Без описания"}</Typography>
            </Box>
            <Tabs value={tab} onChange={(_event, value) => setTab(value)}>
                <Tab value="documents" label={`Документы (${data.documents.length})`}/>
                <Tab value="rag" label="Анализ"/>
            </Tabs>
            {tab === "documents" && (
                <Stack spacing={2} sx={{flex: 1, minHeight: 0}}>
                    <Stack direction="row" spacing={1} alignItems="center">
                        <TextField
                            size="small"
                            placeholder="Название документа"
                            value={title}
                            onChange={(event) => setTitle(event.target.value)}
                            sx={{width: 280}}
                        />
                        <Button variant="contained" component="label" disabled={uploading}>
                            {uploading ? "Загрузка…" : "Загрузить PDF или DOCX"}
                            <input
                                hidden
                                type="file"
                                accept=".pdf,.docx"
                                onChange={(event) => {
                                    const file = event.target.files?.[0];
                                    if (file) {
                                        void onFile(file);
                                    }
                                    event.target.value = "";
                                }}
                            />
                        </Button>
                    </Stack>
                    {uploadError && <Alert severity="error">{uploadError}</Alert>}
                    <Box sx={{flex: 1, minHeight: 0, width: "100%"}}>
                        <DataGrid
                            rows={data.documents}
                            columns={[
                                ...columns,
                                {
                                    field: "actions",
                                    headerName: "",
                                    width: 180,
                                    sortable: false,
                                    filterable: false,
                                    renderCell: (params) => {
                                        const href = mediaUrl(params.row.url);
                                        return (
                                        <Stack direction="row" spacing={1} alignItems="center">
                                            {href && (
                                                <Button size="small" component="a" href={href} target="_blank" rel="noreferrer">Открыть</Button>
                                            )}
                                            <Button
                                                size="small"
                                                color="error"
                                                onClick={() => {
                                                    if (window.confirm("Удалить документ?")) {
                                                        void deleteDocument({auditId, documentId: params.row.id});
                                                    }
                                                }}
                                            >
                                                Удалить
                                            </Button>
                                        </Stack>
                                        );
                                    },
                                },
                            ]}
                            localeText={ruRU.components.MuiDataGrid.defaultProps.localeText}
                            showToolbar
                            disableRowSelectionOnClick
                            hideFooter={data.documents.length <= 10}
                        />
                    </Box>
                </Stack>
            )}
            {tab === "rag" && <RagAnalysisPanel auditId={auditId} documents={data.documents}/>}
        </Stack>
    );
};
