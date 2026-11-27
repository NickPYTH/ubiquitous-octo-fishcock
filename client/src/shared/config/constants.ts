function apiOrigin(): string {
    const protocol = document.location.protocol.replace(":", "");
    const hostname = document.location.hostname;
    const port = document.location.port;
    if (!port || port === "80" || port === "443") {
        return `${protocol}://${hostname}`;
    }
    if (port === "3000") {
        return `${protocol}://${hostname}:8000`;
    }
    return `${protocol}://${hostname}:${port}`;
}

export const host = apiOrigin();

export const wsHost = apiOrigin().replace(/^http/, "ws");
