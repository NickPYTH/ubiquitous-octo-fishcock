import {BaseQueryFn, FetchArgs, FetchBaseQueryError} from "@reduxjs/toolkit/query";
import {apiBaseQuery} from "shared/api/baseQuery";
import {clearSession, setSession} from "../model/sessionSlice";
import {SessionPayload} from "../model/types";

const AUTH_URLS = new Set(["auth/login", "auth/register", "auth/refresh", "auth/logout", "auth/telegram"]);

function urlOf(args: string | FetchArgs): string {
    return typeof args === "string" ? args : args.url;
}

function isSessionPayload(data: unknown): data is SessionPayload {
    return typeof data === "object" && data !== null && "access" in data && "user" in data;
}

export const baseQueryWithReauth: BaseQueryFn<string | FetchArgs, unknown, FetchBaseQueryError> = async (
    args,
    api,
    extra,
) => {
    let result = await apiBaseQuery(args, api, extra);
    if (!result.error || result.error.status !== 401 || AUTH_URLS.has(urlOf(args))) {
        return result;
    }
    const refresh = await apiBaseQuery({url: "auth/refresh", method: "POST"}, api, extra);
    if (isSessionPayload(refresh.data)) {
        api.dispatch(setSession(refresh.data));
        return apiBaseQuery(args, api, extra);
    }
    api.dispatch(clearSession());
    return result;
};
