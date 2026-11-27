import {createSlice, PayloadAction} from "@reduxjs/toolkit";
import {UserModel} from "entities/user";

export type CurrentUserModelStateType = {
    user: UserModel | null;
};

const initialState: CurrentUserModelStateType = {
    user: null,
};

const generalSlice = createSlice({
    name: "userSlice",
    initialState,
    reducers: {
        setCurrentUser: (state, action: PayloadAction<UserModel | null>) => {
            state.user = action.payload;
        },
    },
});

export const {setCurrentUser} = generalSlice.actions;

export default generalSlice.reducer;
