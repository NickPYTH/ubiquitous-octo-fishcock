import {createSlice, PayloadAction} from "@reduxjs/toolkit";
import {UserModel} from "entities/user";
import {SessionPayload, SessionState} from "./types";

const initialState: SessionState = {
    accessToken: null,
    user: null,
    status: "unknown",
};

const sessionSlice = createSlice({
    name: "session",
    initialState,
    reducers: {
        setSession: (state, action: PayloadAction<SessionPayload>) => {
            state.accessToken = action.payload.access;
            state.user = action.payload.user;
            state.status = "authenticated";
        },
        clearSession: (state) => {
            state.accessToken = null;
            state.user = null;
            state.status = "anonymous";
        },
        updateUser: (state, action: PayloadAction<UserModel>) => {
            state.user = action.payload;
        },
    },
});

export const {setSession, clearSession, updateUser} = sessionSlice.actions;
export default sessionSlice.reducer;
