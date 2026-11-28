import {Box, Typography} from "@mui/material";
import {DataGrid, GridColDef} from "@mui/x-data-grid";
import {ruRU} from "@mui/x-data-grid/locales";
import {auditApi, RequirementItem} from "entities/audit";

const columns: GridColDef<RequirementItem>[] = [
    {field: "code", headerName: "Код", width: 180},
    {field: "section", headerName: "Раздел", width: 220},
    {field: "text", headerName: "Требование", flex: 1, minWidth: 320},
];

export const RequirementsPage = () => {
    const {data, isLoading} = auditApi.useListRequirementsQuery("");
    const rows = (data ?? []).map((item) => ({...item, id: item.code}));

    return (
        <Box sx={{height: "100%", minHeight: 0, display: "flex", flexDirection: "column"}}>
            <Typography variant="h5" sx={{mb: 2}}>Требования приказа ФСТЭК № 117</Typography>
            <Box sx={{flex: 1, minHeight: 0, width: "100%"}}>
                <DataGrid
                    rows={rows}
                    columns={columns}
                    loading={isLoading}
                    localeText={ruRU.components.MuiDataGrid.defaultProps.localeText}
                    showToolbar
                    disableRowSelectionOnClick
                    pageSizeOptions={[20, 50, 100]}
                    initialState={{pagination: {paginationModel: {pageSize: 20, page: 0}}}}
                />
            </Box>
        </Box>
    );
};
