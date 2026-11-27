import {UserOutlined} from "@ant-design/icons";
import {Alert, Avatar, Button, Space} from "antd";
import {useRef, useState} from "react";
import {useDispatch, useSelector} from "react-redux";
import {sessionApi, updateUser} from "entities/session";
import {errorDetail} from "shared/api/errorText";
import {mediaUrl} from "shared/config/mediaUrl";
import {RootStateType} from "store/store";

const MAX_BYTES = 2 * 1024 * 1024;

export const AvatarPicker = () => {
    const dispatch = useDispatch();
    const user = useSelector((state: RootStateType) => state.session.user);
    const inputRef = useRef<HTMLInputElement>(null);
    const [uploadAvatar, {isLoading: uploading}] = sessionApi.useUploadAvatarMutation();
    const [deleteAvatar, {isLoading: deleting}] = sessionApi.useDeleteAvatarMutation();
    const [error, setError] = useState("");

    if (!user) {
        return null;
    }

    const onFile = async (file: File | undefined) => {
        if (!file) {
            return;
        }
        setError("");
        if (file.size > MAX_BYTES) {
            setError("Файл больше 2 МБ");
            return;
        }
        try {
            const updated = await uploadAvatar(file).unwrap();
            dispatch(updateUser(updated));
        } catch (caught) {
            setError(errorDetail(caught, "Не удалось загрузить аватар"));
        }
    };

    const onDelete = async () => {
        setError("");
        try {
            const updated = await deleteAvatar().unwrap();
            dispatch(updateUser(updated));
        } catch (caught) {
            setError(errorDetail(caught, "Не удалось удалить аватар"));
        }
    };

    return (
        <Space align="center" size={16} style={{marginBottom: 24}}>
            <Avatar size={88} src={mediaUrl(user.avatar)} icon={<UserOutlined/>}/>
            <div>
                <Space>
                    <Button onClick={() => inputRef.current?.click()} loading={uploading}>
                        Загрузить фото
                    </Button>
                    {user.avatar && (
                        <Button danger onClick={onDelete} loading={deleting}>
                            Удалить
                        </Button>
                    )}
                </Space>
                <div style={{marginTop: 8, color: "#8c8c8c"}}>JPEG, PNG, WEBP или GIF, до 2 МБ</div>
                {error && <Alert type="error" showIcon message={error} style={{marginTop: 8}}/>}
                <input
                    ref={inputRef}
                    type="file"
                    accept="image/jpeg,image/png,image/webp,image/gif"
                    hidden
                    onChange={(event) => {
                        const file = event.target.files?.[0];
                        event.target.value = "";
                        void onFile(file);
                    }}
                />
            </div>
        </Space>
    );
};
