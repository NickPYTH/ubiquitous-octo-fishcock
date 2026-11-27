import {Alert, Button, Divider, Form, Input, Typography} from "antd";
import {useState} from "react";
import {useDispatch, useSelector} from "react-redux";
import {sessionApi, updateUser} from "entities/session";
import {errorDetail} from "shared/api/errorText";
import {RootStateType} from "store/store";

type ProfileValues = {
    username: string;
    email: string;
    first_name: string;
    last_name: string;
    current_password?: string;
    new_password?: string;
    new_password_confirm?: string;
};

export const ProfileForm = () => {
    const dispatch = useDispatch();
    const user = useSelector((state: RootStateType) => state.session.user);
    const [updateProfile, {isLoading}] = sessionApi.useUpdateProfileMutation();
    const [error, setError] = useState("");
    const [saved, setSaved] = useState(false);

    if (!user) {
        return null;
    }

    const onFinish = async (values: ProfileValues) => {
        setError("");
        setSaved(false);
        try {
            const updated = await updateProfile({
                username: values.username.trim(),
                email: values.email?.trim() ?? "",
                first_name: values.first_name?.trim() ?? "",
                last_name: values.last_name?.trim() ?? "",
                current_password: values.current_password ?? "",
                new_password: values.new_password ?? "",
                new_password_confirm: values.new_password_confirm ?? "",
            }).unwrap();
            dispatch(updateUser(updated));
            setSaved(true);
        } catch (caught) {
            setError(errorDetail(caught, "Не удалось сохранить данные"));
        }
    };

    return (
        <Form<ProfileValues>
            layout="vertical"
            requiredMark={false}
            initialValues={{
                username: user.username,
                email: user.email,
                first_name: user.first_name,
                last_name: user.last_name,
            }}
            onFinish={onFinish}
            onValuesChange={() => setSaved(false)}
        >
            {error && <Alert type="error" showIcon message={error} style={{marginBottom: 16}}/>}
            {saved && <Alert type="success" showIcon message="Данные сохранены" style={{marginBottom: 16}}/>}
            <Form.Item label="Логин" name="username" rules={[{required: true, message: "Введите логин"}]}>
                <Input autoComplete="username"/>
            </Form.Item>
            <Form.Item label="Имя" name="first_name">
                <Input autoComplete="given-name"/>
            </Form.Item>
            <Form.Item label="Фамилия" name="last_name">
                <Input autoComplete="family-name"/>
            </Form.Item>
            <Form.Item label="Эл. почта" name="email" rules={[{type: "email", message: "Некорректный адрес почты"}]}>
                <Input autoComplete="email"/>
            </Form.Item>
            {user.telegram_username && (
                <Typography.Paragraph type="secondary">
                    Telegram: @{user.telegram_username}
                </Typography.Paragraph>
            )}
            <Divider plain>Пароль</Divider>
            {user.has_password === false && (
                <Typography.Paragraph type="secondary">
                    Пароль ещё не задан. Его можно установить ниже.
                </Typography.Paragraph>
            )}
            {user.has_password !== false && (
                <Form.Item label="Текущий пароль" name="current_password">
                    <Input.Password autoComplete="current-password"/>
                </Form.Item>
            )}
            <Form.Item label="Новый пароль" name="new_password">
                <Input.Password autoComplete="new-password"/>
            </Form.Item>
            <Form.Item
                label="Повтор нового пароля"
                name="new_password_confirm"
                dependencies={["new_password"]}
                rules={[
                    ({getFieldValue}) => ({
                        validator(_, value) {
                            const next = getFieldValue("new_password");
                            if (!next && !value) {
                                return Promise.resolve();
                            }
                            if (next === value) {
                                return Promise.resolve();
                            }
                            return Promise.reject(new Error("Пароли не совпадают"));
                        },
                    }),
                ]}
            >
                <Input.Password autoComplete="new-password"/>
            </Form.Item>
            <Button type="primary" htmlType="submit" loading={isLoading}>
                Сохранить
            </Button>
        </Form>
    );
};
