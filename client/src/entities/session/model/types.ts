import {UserModel} from "entities/user";

export type SessionStatus = "unknown" | "anonymous" | "authenticated";

export type SessionPayload = {
    access: string;
    user: UserModel;
};

export type TelegramLoginPayload = {
    id: number;
    auth_date: number;
    hash: string;
    first_name?: string;
    last_name?: string;
    username?: string;
    photo_url?: string;
};

export type SessionState = {
    accessToken: string | null;
    user: UserModel | null;
    status: SessionStatus;
};
