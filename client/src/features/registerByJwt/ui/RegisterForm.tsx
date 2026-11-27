import {Alert, Button, Form, Input} from "antd";
import {useState} from "react";
import {useDispatch} from "react-redux";
import {useNavigate} from "react-router-dom";
import {sessionApi, setSession} from "entities/session";
import {errorDetail} from "shared/api/errorText";

type RegisterValues = {
    username: string;
    email?: string;
    password: string;
    password_confirm: string;
};

export const RegisterForm = () => {
    const dispatch = useDispatch();
    const navigate = useNavigate();
    const [register, {isLoading}] = sessionApi.useRegisterMutation();
    const [error, setError] = useState("");

    const onFinish = async (values: RegisterValues) => {
        setError("");
        try {
            const data = await register({
                username: values.username.trim(),
                email: values.email?.trim() ?? "",
                password: values.password,
                password_confirm: values.password_confirm,
            }).unwrap();
            dispatch(setSession(data));
            navigate("/");
        } catch (caught) {
            setError(errorDetail(caught, "Не удалось зарегистрироваться"));
        }
    };

    return (
        <Form<RegisterValues> layout="vertical" onFinish={onFinish} requiredMark={false}>
            {error && <Alert type="error" showIcon message={error} style={{marginBottom: 16}}/>}
            <Form.Item label="Логин" name="username" rules={[{required: true, message: "Введите логин"}]}>
                <Input autoComplete="username" autoFocus/>
            </Form.Item>
            <Form.Item label="Эл. почта" name="email" rules={[{type: "email", message: "Некорректный адрес почты"}]}>
                <Input autoComplete="email"/>
            </Form.Item>
            <Form.Item label="Пароль" name="password" rules={[{required: true, message: "Введите пароль"}]}>
                <Input.Password autoComplete="new-password"/>
            </Form.Item>
            <Form.Item
                label="Повтор пароля"
                name="password_confirm"
                dependencies={["password"]}
                rules={[
                    {required: true, message: "Повторите пароль"},
                    ({getFieldValue}) => ({
                        validator(_, value) {
                            if (!value || getFieldValue("password") === value) {
                                return Promise.resolve();
                            }
                            return Promise.reject(new Error("Пароли не совпадают"));
                        },
                    }),
                ]}
            >
                <Input.Password autoComplete="new-password"/>
            </Form.Item>
            <Button type="primary" htmlType="submit" loading={isLoading} block>
                Зарегистрироваться
            </Button>
        </Form>
    );
};
