import {host} from "./constants";

export function mediaUrl(path: string | null | undefined): string | undefined {
    if (!path) {
        return undefined;
    }
    if (/^https?:\/\//i.test(path)) {
        return path;
    }
    return `${host}${path.startsWith("/") ? path : `/${path}`}`;
}
