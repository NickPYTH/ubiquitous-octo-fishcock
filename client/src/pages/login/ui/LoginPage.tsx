import {Card, Spin} from "antd";
import {Link, Navigate, useLocation} from "react-router-dom";
import {useSelector} from "react-redux";
import {RootStateType} from "store/store";
import {LoginForm} from "features/authByJwt";

export const LoginPage = () => {
    const status = useSelector((state: RootStateType) => state.session.status);
    const location = useLocation();
    if (status === "unknown") {
        return <Spin/>;
    }
    if (status === "authenticated") {
        const from = (location.state as {from?: {pathname?: string; search?: string}} | null)?.from;
        const next = from?.pathname && !from.pathname.startsWith("/login")
            ? `${from.pathname}${from.search ?? ""}`
            : "/";
        return <Navigate to={next} replace/>;
    }
    return (
        <div style={{minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", background: "#f5f5f5", padding: 16}}>
            <Card title="Вход" style={{width: 420, maxWidth: "100%"}}>
                <LoginForm/>
                <div style={{marginTop: 16, textAlign: "center"}}>
                    <Link to="/register">Нет аккаунта? Зарегистрироваться</Link>
                </div>
            </Card>
        </div>
    );
};
