import {combineReducers, configureStore} from "@reduxjs/toolkit";
import {sessionApi, sessionReducer} from "entities/session";
import userSlice from "./slice/GeneralSlice";

const rootReducer = combineReducers({
    currentUser: userSlice,
    session: sessionReducer,
    [sessionApi.reducerPath]: sessionApi.reducer,
});

export const setupStore = () => {
    return configureStore({
        reducer: rootReducer,
        middleware: (getDefaultMiddleware) =>
            getDefaultMiddleware().concat(sessionApi.middleware),
    });
};

export type RootState = ReturnType<typeof rootReducer>;
export type RootStateType = RootState;
export type AppStore = ReturnType<typeof setupStore>;
export type AppDispatch = AppStore["dispatch"];
