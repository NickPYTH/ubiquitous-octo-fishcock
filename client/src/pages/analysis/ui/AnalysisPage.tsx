import {Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, Card, CardContent, Chip, Dialog, DialogContent, DialogTitle, Pagination, Stack, TextField, Typography} from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import {useMemo, useState} from "react";
import {Link, useParams} from "react-router-dom";
import {ragApi, RagFinding} from "entities/rag";
import {downloadAnalysisReport} from "../lib/downloadReport";
import {AnalysisChat} from "./AnalysisChat";

const JOB_STATUS: Record<string, string> = {
    pending: "в очереди",
    running: "идёт анализ",
    done: "готово",
    failed: "ошибка",
};

const FINDING_STATUS: Record<string, string> = {
    FULFILLED: "покрыто",
    PARTIAL: "частично",
    GAP: "не подтверждено",
    "N/A": "не применяется",
};

type Coverage = "fulfilled" | "partial";

function statusColor(status: string): "success" | "warning" | "error" | "info" | "default" {
    if (status === "done" || status === "FULFILLED") return "success";
    if (status === "PARTIAL" || status === "running") return "warning";
    if (status === "N/A" || status === "pending") return "info";
    if (status === "failed" || status === "GAP") return "error";
    return "default";
}

function coverageOf(findings: RagFinding[]): Map<number, Coverage> {
    const rank: Record<Coverage, number> = {partial: 1, fulfilled: 2};
    const best = new Map<number, Coverage>();
    findings.forEach((finding) => {
        const coverage: Coverage | null = finding.status === "FULFILLED"
            ? "fulfilled"
            : finding.status === "PARTIAL"
                ? "partial"
                : null;
        if (!coverage) {
            return;
        }
        (finding.evidence ?? []).forEach((item) => {
            if (typeof item.chunk_ordinal !== "number") {
                return;
            }
            const current = best.get(item.chunk_ordinal);
            if (!current || rank[coverage] > rank[current]) {
                best.set(item.chunk_ordinal, coverage);
            }
        });
    });
    return best;
}

const PAGE_SIZE = 4;
const STATUS_FILTERS = ["all", "FULFILLED", "PARTIAL", "GAP", "N/A"] as const;

export const AnalysisPage = () => {
    const params = useParams();
    const analysisId = Number(params.analysisId);
    const [mapOpen, setMapOpen] = useState(false);
    const [statusFilter, setStatusFilter] = useState<(typeof STATUS_FILTERS)[number]>("all");
    const [search, setSearch] = useState("");
    const [page, setPage] = useState(1);
    const [chatOpen, setChatOpen] = useState(false);
    const {data, isLoading, error} = ragApi.useGetAnalysisQuery(analysisId, {
        skip: !analysisId,
        pollingInterval: 0,
    });
    const running = data?.status === "pending" || data?.status === "running";
    const {data: live} = ragApi.useGetAnalysisQuery(analysisId, {
        skip: !analysisId || !running,
        pollingInterval: running ? 5000 : 0,
    });
    const analysis = live ?? data;
    const {data: chunks} = ragApi.useListChunksQuery(analysis?.target_id ?? 0, {skip: !analysis?.target_id});
    const findings = analysis?.report?.findings ?? [];
    const coverage = useMemo(() => coverageOf(findings), [findings]);
    const summary = analysis?.report?.summary ?? {};

    if (!analysisId || error) {
        return (
            <Stack spacing={2}>
                <Typography variant="h5">Анализ не найден</Typography>
                <Button component={Link} to="/">К проверкам</Button>
            </Stack>
        );
    }
    if (isLoading || !analysis) {
        return <Typography>Загрузка…</Typography>;
    }

    const marks = Array.from(coverage.values());
    const covered = marks.filter((item) => item === "fulfilled").length;
    const partialCount = marks.filter((item) => item === "partial").length;
    const needle = search.trim().toLowerCase();
    const visible = findings.filter((finding) => {
        if (statusFilter !== "all" && finding.status !== statusFilter) {
            return false;
        }
        if (!needle) {
            return true;
        }
        const haystack = [
            finding.req_id,
            finding.requirement,
            finding.rationale,
            FINDING_STATUS[finding.status],
            ...(finding.evidence ?? []).map((item) => item.text),
        ].join(" ").toLowerCase();
        return haystack.includes(needle);
    });
    const list = chunks ?? [];
    const pageCount = Math.max(1, Math.ceil(list.length / PAGE_SIZE));
    const safePage = Math.min(page, pageCount);
    const pageChunks = list.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);
    const highlighted = list
        .map((chunk, index) => ({chunk, index, mark: coverage.get(chunk.ordinal)}))
        .filter((item) => item.mark);

    const openChunk = (index: number, ordinal: number) => {
        setPage(Math.floor(index / PAGE_SIZE) + 1);
        window.setTimeout(() => {
            document.getElementById(`coverage-${ordinal}`)?.scrollIntoView({block: "start"});
        }, 0);
    };

    return (
        <Stack spacing={2} sx={{flex: 1, minHeight: 0, overflow: "hidden"}}>
            <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap" alignItems="center">
                <Typography variant="h5">Анализ {analysis.id}. {analysis.target_name || "Документ"}</Typography>
                <Chip color={statusColor(analysis.status)} label={JOB_STATUS[analysis.status] ?? analysis.status}/>
            </Stack>
            <Typography color="text.secondary">
                Документ разбирается по пунктам приказа. Зелёный фрагмент подтверждает требование, жёлтый закрывает его частично.
            </Typography>
            {analysis.error && <Alert severity="error">{analysis.error}</Alert>}
            {analysis.report?.early_exit && analysis.report.early_reason && (
                <Alert severity="warning">{analysis.report.early_reason}</Alert>
            )}
            <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap" alignItems="center" sx={{width: "100%"}}>
                <Button variant="contained" onClick={() => { setPage(1); setMapOpen(true); }} disabled={!list.length}>
                    Карта покрытия документа
                </Button>
                {STATUS_FILTERS.map((item) => (
                    <Chip
                        key={item}
                        clickable
                        color={statusFilter === item ? "primary" : "default"}
                        variant={statusFilter === item ? "filled" : "outlined"}
                        label={item === "all" ? `Все ${summary.total ?? findings.length}` : `${FINDING_STATUS[item]} ${summary[item] ?? 0}`}
                        onClick={() => setStatusFilter(item)}
                    />
                ))}
                <TextField
                    size="small"
                    placeholder="Поиск"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    sx={{width: 220}}
                />
                <Stack direction="row" spacing={1} sx={{ml: "auto"}}>
                    <Button variant="outlined" onClick={() => setChatOpen(true)}>
                        Чат
                    </Button>
                    <Button variant="outlined" onClick={() => downloadAnalysisReport(analysis)} disabled={!findings.length}>
                        Скачать отчёт
                    </Button>
                </Stack>
            </Stack>
            <Stack spacing={1} sx={{flex: 1, minHeight: 0, overflowY: "auto", pr: 0.5}}>
                {visible.map((finding, index) => (
                    <Accordion
                        key={`${finding.req_id ?? "row"}-${index}`}
                        disableGutters
                        sx={{
                            bgcolor: "#e4e7ec",
                            border: "1px solid #d3d7de",
                            borderRadius: 1,
                            "&:before": {display: "none"},
                            "&.Mui-expanded": {margin: 0},
                        }}
                    >
                        <AccordionSummary expandIcon={<ExpandMoreIcon/>}>
                            <Stack direction="row" spacing={1} alignItems="center" sx={{width: "100%", pr: 1}}>
                                <Typography variant="subtitle2" sx={{minWidth: 120}}>{finding.req_id || "Без кода"}</Typography>
                                <Chip size="small" color={statusColor(finding.status)} label={FINDING_STATUS[finding.status] ?? finding.status}/>
                                <Typography noWrap sx={{flex: 1}}>{finding.requirement}</Typography>
                            </Stack>
                        </AccordionSummary>
                        <AccordionDetails>
                            <Stack spacing={1.5}>
                                <Card variant="outlined">
                                    <CardContent>
                                        <Typography variant="overline" color="text.secondary">Требование</Typography>
                                        <Typography sx={{whiteSpace: "pre-wrap"}}>{finding.requirement}</Typography>
                                    </CardContent>
                                </Card>
                                <Card variant="outlined" sx={{bgcolor: "#f3f7ff"}}>
                                    <CardContent>
                                        <Typography variant="overline" color="primary">Комментарий</Typography>
                                        <Typography sx={{whiteSpace: "pre-wrap"}}>{finding.rationale || "Комментарий не указан"}</Typography>
                                    </CardContent>
                                </Card>
                                {(finding.evidence ?? []).map((item, evidenceIndex) => (
                                    <Card key={evidenceIndex} variant="outlined" sx={{bgcolor: "#f7f7f7"}}>
                                        <CardContent>
                                            <Typography variant="overline" color="text.secondary">
                                                Фрагмент {typeof item.chunk_ordinal === "number" ? item.chunk_ordinal + 1 : evidenceIndex + 1}
                                            </Typography>
                                            <Typography sx={{whiteSpace: "pre-wrap"}}>{item.text || "Текст фрагмента не сохранён"}</Typography>
                                        </CardContent>
                                    </Card>
                                ))}
                            </Stack>
                        </AccordionDetails>
                    </Accordion>
                ))}
                {!visible.length && <Typography color="text.secondary">Нет пунктов по выбранному фильтру.</Typography>}
            </Stack>
            <AnalysisChat analysisId={analysis.id} open={chatOpen} onClose={() => setChatOpen(false)}/>
            <Dialog open={mapOpen} onClose={() => setMapOpen(false)} fullWidth maxWidth="lg">
                <DialogTitle>Карта покрытия документа</DialogTitle>
                <DialogContent sx={{display: "flex", flexDirection: "column", overflow: "hidden", height: "75vh"}}>
                    <Stack direction="row" spacing={1} sx={{mb: 2, flexShrink: 0}} useFlexGap flexWrap="wrap">
                        <Chip sx={{bgcolor: "#e8f5e9"}} label={`Покрыто: ${covered}`}/>
                        <Chip sx={{bgcolor: "#fff8e1"}} label={`Частично: ${partialCount}`}/>
                        <Chip label={`Без подтверждения: ${list.length - coverage.size}`}/>
                    </Stack>
                    <Stack direction="row" spacing={2} sx={{flex: 1, minHeight: 0}}>
                        <Stack spacing={1} sx={{width: 240, flexShrink: 0, overflow: "auto"}}>
                            <Typography variant="subtitle2">Подсвеченные фрагменты</Typography>
                            {highlighted.map((item) => (
                                <Button
                                    key={item.chunk.ordinal}
                                    size="small"
                                    variant="outlined"
                                    onClick={() => openChunk(item.index, item.chunk.ordinal)}
                                    sx={{
                                        justifyContent: "flex-start",
                                        bgcolor: item.mark === "fulfilled" ? "#e8f5e9" : "#fff8e1",
                                        borderColor: item.mark === "fulfilled" ? "#2e7d32" : "#f9a825",
                                    }}
                                >
                                    Фрагмент {item.chunk.ordinal + 1}, {item.mark === "fulfilled" ? "покрыто" : "частично"}
                                </Button>
                            ))}
                            {!highlighted.length && <Typography variant="body2" color="text.secondary">Подсвеченных фрагментов нет.</Typography>}
                        </Stack>
                        <Stack spacing={1} sx={{flex: 1, minWidth: 0, minHeight: 0, overflow: "auto"}}>
                            {pageChunks.map((chunk) => {
                                const mark = coverage.get(chunk.ordinal);
                                const background = mark === "fulfilled" ? "#e8f5e9" : mark === "partial" ? "#fff8e1" : "#fafafa";
                                const border = mark === "fulfilled" ? "#2e7d32" : mark === "partial" ? "#f9a825" : "#e0e0e0";
                                return (
                                    <Box id={`coverage-${chunk.ordinal}`} key={chunk.ordinal} sx={{p: 1.5, borderRadius: 1, bgcolor: background, borderLeft: `6px solid ${border}`}}>
                                        <Typography variant="caption" color="text.secondary">
                                            Фрагмент {chunk.ordinal + 1}{chunk.section_path ? `, ${chunk.section_path}` : ""}
                                            {mark === "fulfilled" ? ", покрыто" : mark === "partial" ? ", частично" : ""}
                                        </Typography>
                                        <Typography variant="body2" sx={{whiteSpace: "pre-wrap"}}>{chunk.text}</Typography>
                                    </Box>
                                );
                            })}
                            <Pagination count={pageCount} page={safePage} onChange={(_event, value) => setPage(value)}/>
                        </Stack>
                    </Stack>
                </DialogContent>
            </Dialog>
        </Stack>
    );
};
