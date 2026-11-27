export function errorDetail(error: unknown, fallback: string): string {
    if (typeof error === "object" && error !== null && "status" in error) {
        const status = (error as {status?: unknown}).status;
        if (status === "FETCH_ERROR") {
            return "Сервер недоступен";
        }
    }
    if (typeof error === "object" && error !== null && "data" in error) {
        const data = (error as {data?: unknown}).data;
        if (typeof data === "object" && data !== null && "detail" in data) {
            const detail = (data as {detail?: unknown}).detail;
            if (typeof detail === "string" && detail.trim()) {
                return detail;
            }
        }
    }
    return fallback;
}
