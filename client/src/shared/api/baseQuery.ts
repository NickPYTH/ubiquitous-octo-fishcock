import {BaseQueryFn, FetchArgs, FetchBaseQueryError, fetchBaseQuery} from "@reduxjs/toolkit/query/react";
import {host} from "shared/config/constants";

type StateWithSession = {
    session?: {
        accessToken: string | null;
    };
};

export const apiBaseQuery = fetchBaseQuery({
    baseUrl: `${host}/api/`,
    credentials: "include",
    prepareHeaders: (headers, {getState}) => {
        headers.set("X-Requested-With", "XMLHttpRequest");
        const token = (getState() as StateWithSession).session?.accessToken;
        if (token) {
            headers.set("Authorization", `Bearer ${token}`);
        }
        return headers;
    },
});

export type ApiBaseQuery = BaseQueryFn<string | FetchArgs, unknown, FetchBaseQueryError>;
