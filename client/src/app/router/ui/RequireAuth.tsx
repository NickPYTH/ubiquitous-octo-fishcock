import {Spin} from "antd";
import {Navigate, Outlet} from "react-router-dom";
import {useSelector} from "react-redux";
import {RootStateType} from "store/store";

export const RequireAuth = () => {
    const status = useSelector((state: RootStateType) => state.session.status);
    if (status === "unknown") {
        return <Spin/>;
    }
    if (status !== "authenticated") {
        return <Navigate to="/login" replace/>;
    }
    return <Outlet/>;
};
