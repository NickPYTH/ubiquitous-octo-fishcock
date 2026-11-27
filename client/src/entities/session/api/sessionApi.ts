import {createApi} from "@reduxjs/toolkit/query/react";
import {UserModel} from "entities/user";
import {SessionPayload, TelegramLoginPayload} from "../model/types";
import {baseQueryWithReauth} from "./baseQueryWithReauth";

export type RegisterBody = {
    username: string;
    password: string;
    password_confirm: string;
    email?: string;
    first_name?: string;
    last_name?: string;
};

export type ProfileBody = {
    username: string;
    email: string;
    first_name: string;
    last_name: string;
    current_password?: string;
    new_password?: string;
    new_password_confirm?: string;
};

export const sessionApi = createApi({
    reducerPath: "sessionApi",
    baseQuery: baseQueryWithReauth,
    endpoints: (build) => ({
        register: build.mutation<SessionPayload, RegisterBody>({
            query: (body) => ({url: "auth/register", method: "POST", body}),
        }),
        login: build.mutation<SessionPayload, {username: string; password: string}>({
            query: (body) => ({url: "auth/login", method: "POST", body}),
        }),
        updateProfile: build.mutation<UserModel, ProfileBody>({
            query: (body) => ({url: "auth/me", method: "PATCH", body}),
        }),
        uploadAvatar: build.mutation<UserModel, File>({
            query: (file) => {
                const body = new FormData();
                body.append("file", file);
                return {url: "auth/avatar", method: "POST", body};
            },
        }),
        deleteAvatar: build.mutation<UserModel, void>({
            query: () => ({url: "auth/avatar", method: "DELETE"}),
        }),
        telegramLogin: build.mutation<SessionPayload, TelegramLoginPayload>({
            query: (body) => ({url: "auth/telegram", method: "POST", body}),
        }),
        refresh: build.mutation<SessionPayload, void>({
            query: () => ({url: "auth/refresh", method: "POST"}),
        }),
        logout: build.mutation<{detail: string}, void>({
            query: () => ({url: "auth/logout", method: "POST"}),
        }),
    }),
});
