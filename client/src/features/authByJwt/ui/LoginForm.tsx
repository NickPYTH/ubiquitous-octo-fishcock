import {Alert, Button, Form, Input} from "antd";
import {useState} from "react";
import {useDispatch} from "react-redux";
import {useNavigate} from "react-router-dom";
import {sessionApi, setSession} from "entities/session";
import {errorDetail} from "shared/api/errorText";

type LoginValues = {
    username: string;
    password: string;
};

export const LoginForm = () => {
    const dispatch = useDispatch();
    const navigate = useNavigate();
    const [login, {isLoading}] = sessionApi.useLoginMutation();
    const [error, setError] = useState("");

    const onFinish = async (values: LoginValues) => {
        setError("");
        try {
            const data = await login({username: values.username.trim(), password: values.password}).unwrap();
            dispatch(setSession(data));
            navigate("/");
        } catch (caught) {
            setError(errorDetail(caught, "Не удалось выполнить вход"));
        }
    };

    return (
        <Form<LoginValues> layout="vertical" onFinish={onFinish} requiredMark={false}>
            {error && <Alert type="error" showIcon message={error} style={{marginBottom: 16}}/>}
            <Form.Item label="Логин" name="username" rules={[{required: true, message: "Введите логин"}]}>
                <Input autoComplete="username" autoFocus/>
            </Form.Item>
            <Form.Item label="Пароль" name="password" rules={[{required: true, message: "Введите пароль"}]}>
                <Input.Password autoComplete="current-password"/>
            </Form.Item>
            <Button type="primary" htmlType="submit" loading={isLoading} block>
                Войти
            </Button>
        </Form>
    );
};
