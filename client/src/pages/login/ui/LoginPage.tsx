import {Card, Divider, Spin} from "antd";
import {Link, Navigate} from "react-router-dom";
import {useSelector} from "react-redux";
import {RootStateType} from "store/store";
import {LoginForm} from "features/authByJwt";
import {TelegramLoginButton} from "features/authByTelegram";

export const LoginPage = () => {
    const status = useSelector((state: RootStateType) => state.session.status);
    if (status === "unknown") {
        return <Spin/>;
    }
    if (status === "authenticated") {
        return <Navigate to="/" replace/>;
    }
    return (
        <div style={{minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", background: "#f5f5f5", padding: 16}}>
            <Card title="Вход" style={{width: 420, maxWidth: "100%"}}>
                <LoginForm/>
                <div style={{marginTop: 16, textAlign: "center"}}>
                    <Link to="/register">Нет аккаунта? Зарегистрироваться</Link>
                </div>
                <Divider plain>или</Divider>
                <TelegramLoginButton/>
            </Card>
        </div>
    );
};
