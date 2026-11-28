import {Alert, Box, Button, Dialog, DialogContent, DialogTitle, Stack, TextField, Typography} from "@mui/material";
import {useEffect, useRef, useState} from "react";
import {ragApi} from "entities/rag";
import {errorDetail} from "shared/api/errorText";

type Props = {
    analysisId: number;
    open: boolean;
    onClose: () => void;
};

export const AnalysisChat = ({analysisId, open, onClose}: Props) => {
    const scroller = useRef<HTMLDivElement>(null);
    const [draft, setDraft] = useState("");
    const {data: messages = [], isLoading} = ragApi.useListChatQuery(analysisId, {skip: !open || !analysisId});
    const [sendChat, {isLoading: sending, error}] = ragApi.useSendChatMutation();

    useEffect(() => {
        const node = scroller.current;
        if (node) {
            node.scrollTop = node.scrollHeight;
        }
    }, [messages, sending, open]);

    const submit = async () => {
        const message = draft.trim();
        if (!message || sending) {
            return;
        }
        setDraft("");
        try {
            await sendChat({id: analysisId, message}).unwrap();
        } catch {
            setDraft(message);
        }
    };

    return (
        <Dialog open={open} onClose={sending ? undefined : onClose} fullWidth maxWidth="md">
            <DialogTitle>Чат по анализу</DialogTitle>
            <DialogContent sx={{display: "flex", flexDirection: "column", height: "70vh", overflow: "hidden"}}>
                <Typography variant="body2" color="text.secondary" sx={{mb: 1, flexShrink: 0}}>
                    Можно уточнить документ и выводы этого анализа. Переписка сохранится для него.
                </Typography>
                <Box ref={scroller} sx={{flex: 1, minHeight: 0, overflowY: "auto", pr: 0.5}}>
                    <Stack spacing={1}>
                        {isLoading && <Typography color="text.secondary">Загрузка переписки…</Typography>}
                        {!isLoading && !messages.length && (
                            <Typography color="text.secondary">Сообщений пока нет. Спросите про документ или пункт анализа.</Typography>
                        )}
                        {messages.map((item) => {
                            const mine = item.role === "user";
                            return (
                                <Box
                                    key={item.id}
                                    sx={{
                                        alignSelf: mine ? "flex-end" : "flex-start",
                                        maxWidth: "85%",
                                        px: 1.5,
                                        py: 1,
                                        borderRadius: 1,
                                        bgcolor: mine ? "#e3f2fd" : "#eef0f3",
                                        border: "1px solid",
                                        borderColor: mine ? "#bbdefb" : "#d5d8de",
                                    }}
                                >
                                    <Typography variant="caption" color="text.secondary">{mine ? "Вы" : "Ассистент"}</Typography>
                                    <Typography sx={{whiteSpace: "pre-wrap"}}>{item.content}</Typography>
                                </Box>
                            );
                        })}
                        {sending && <Typography color="text.secondary">Готовлю ответ…</Typography>}
                    </Stack>
                </Box>
                {error && <Alert severity="error" sx={{mt: 1}}>{errorDetail(error, "Не удалось получить ответ")}</Alert>}
                <Stack direction="row" spacing={1} sx={{mt: 1, flexShrink: 0}} alignItems="flex-end">
                    <TextField
                        fullWidth
                        multiline
                        maxRows={4}
                        size="small"
                        placeholder="Сообщение"
                        value={draft}
                        disabled={sending}
                        onChange={(event) => setDraft(event.target.value)}
                        onKeyDown={(event) => {
                            if (event.key === "Enter" && !event.shiftKey) {
                                event.preventDefault();
                                void submit();
                            }
                        }}
                    />
                    <Button variant="contained" onClick={() => void submit()} disabled={sending || !draft.trim()}>
                        Отправить
                    </Button>
                </Stack>
            </DialogContent>
        </Dialog>
    );
};
