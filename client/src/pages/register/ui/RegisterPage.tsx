import {Card, Spin} from "antd";
import {Link, Navigate} from "react-router-dom";
import {useSelector} from "react-redux";
import {RootStateType} from "store/store";
import {RegisterForm} from "features/registerByJwt";

export const RegisterPage = () => {
    const status = useSelector((state: RootStateType) => state.session.status);
    if (status === "unknown") {
        return <Spin/>;
    }
    if (status === "authenticated") {
        return <Navigate to="/" replace/>;
    }
    return (
        <div style={{minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", background: "#f5f5f5", padding: 16}}>
            <Card title="Регистрация" style={{width: 420, maxWidth: "100%"}}>
                <RegisterForm/>
                <div style={{marginTop: 16, textAlign: "center"}}>
                    <Link to="/login">Уже есть аккаунт? Войти</Link>
                </div>
            </Card>
        </div>
    );
};
