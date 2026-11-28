import {combineReducers, configureStore} from "@reduxjs/toolkit";
import {auditApi} from "entities/audit";
import {ragApi} from "entities/rag";
import {sessionApi, sessionReducer} from "entities/session";
import userSlice from "./slice/GeneralSlice";

const rootReducer = combineReducers({
    currentUser: userSlice,
    session: sessionReducer,
    [sessionApi.reducerPath]: sessionApi.reducer,
    [auditApi.reducerPath]: auditApi.reducer,
    [ragApi.reducerPath]: ragApi.reducer,
});

export const setupStore = () => {
    return configureStore({
        reducer: rootReducer,
        middleware: (getDefaultMiddleware) =>
            getDefaultMiddleware().concat(sessionApi.middleware, auditApi.middleware, ragApi.middleware),
    });
};

export type RootState = ReturnType<typeof rootReducer>;
export type RootStateType = RootState;
export type AppStore = ReturnType<typeof setupStore>;
export type AppDispatch = AppStore["dispatch"];
