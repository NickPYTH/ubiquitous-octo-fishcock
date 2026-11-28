import {UserModel} from "entities/user";

export type SessionStatus = "unknown" | "anonymous" | "authenticated";

export type SessionPayload = {
    access: string;
    user: UserModel;
};

export type SessionState = {
    accessToken: string | null;
    user: UserModel | null;
    status: SessionStatus;
};
