import {Card} from "antd";
import {AvatarPicker} from "features/editAvatar";
import {ProfileForm} from "features/editProfile";

export const ProfilePage = () => {
    return (
        <Card title="Личный кабинет" style={{maxWidth: 560}}>
            <AvatarPicker/>
            <ProfileForm/>
        </Card>
    );
};
