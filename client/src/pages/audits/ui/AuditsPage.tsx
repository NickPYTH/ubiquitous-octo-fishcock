import {Alert, Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, Stack, TextField, Typography} from "@mui/material";
import {DataGrid, GridColDef} from "@mui/x-data-grid";
import {ruRU} from "@mui/x-data-grid/locales";
import dayjs from "dayjs";
import {useState} from "react";
import {useNavigate} from "react-router-dom";
import {auditApi, AuditSummary} from "entities/audit";
import {errorDetail} from "shared/api/errorText";

const columns: GridColDef<AuditSummary>[] = [
    {field: "id", headerName: "ID", width: 70},
    {field: "name", headerName: "Название", flex: 1, minWidth: 200},
    {field: "description", headerName: "Описание", flex: 1.2, minWidth: 220},
    {field: "documents_count", headerName: "Документов", width: 130, type: "number"},
    {field: "owner_username", headerName: "Создатель", width: 160},
    {
        field: "created_at",
        headerName: "Создана",
        width: 170,
        valueFormatter: (value) => value ? dayjs(String(value)).format("DD.MM.YYYY HH:mm") : "",
    },
];

export const AuditsPage = () => {
    const navigate = useNavigate();
    const {data, isLoading} = auditApi.useListAuditsQuery();
    const [createAudit, {isLoading: creating}] = auditApi.useCreateAuditMutation();
    const [open, setOpen] = useState(false);
    const [name, setName] = useState("");
    const [description, setDescription] = useState("");
    const [error, setError] = useState("");

    const submit = async () => {
        setError("");
        try {
            const created = await createAudit({name: name.trim(), description: description.trim()}).unwrap();
            setOpen(false);
            setName("");
            setDescription("");
            navigate(`/audits/${created.id}`);
        } catch (caught) {
            setError(errorDetail(caught, "Не удалось создать проверку"));
        }
    };

    return (
        <Stack spacing={2} sx={{height: "100%", minHeight: 0}}>
            <Stack direction="row" justifyContent="space-between" alignItems="center">
                <Typography variant="h5">Проверки</Typography>
                <Button variant="contained" onClick={() => setOpen(true)}>Новая проверка</Button>
            </Stack>
            <Box sx={{flex: 1, minHeight: 0, width: "100%"}}>
                <DataGrid
                    rows={data ?? []}
                    columns={columns}
                    loading={isLoading}
                    localeText={ruRU.components.MuiDataGrid.defaultProps.localeText}
                    showToolbar
                    disableRowSelectionOnClick
                    pageSizeOptions={[10, 25, 50]}
                    initialState={{pagination: {paginationModel: {pageSize: 10, page: 0}}}}
                    onRowClick={(params) => navigate(`/audits/${params.id}`)}
                    sx={{"& .MuiDataGrid-row": {cursor: "pointer"}}}
                />
            </Box>
            <Dialog open={open} onClose={() => setOpen(false)} fullWidth maxWidth="sm">
                <DialogTitle>Новая проверка</DialogTitle>
                <DialogContent>
                    <Stack spacing={2} sx={{pt: 1}}>
                        {error && <Alert severity="error">{error}</Alert>}
                        <TextField label="Информационная система" value={name} onChange={(event) => setName(event.target.value)} autoFocus/>
                        <TextField label="Описание" value={description} onChange={(event) => setDescription(event.target.value)} multiline minRows={3}/>
                    </Stack>
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setOpen(false)}>Отмена</Button>
                    <Button variant="contained" disabled={!name.trim() || creating} onClick={() => void submit()}>Создать</Button>
                </DialogActions>
            </Dialog>
        </Stack>
    );
};
