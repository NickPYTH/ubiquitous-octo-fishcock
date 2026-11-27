import {Card} from "antd";
import {ProfileForm} from "features/editProfile";

export const ProfilePage = () => {
    return (
        <Card title="Личный кабинет" style={{maxWidth: 560}}>
            <ProfileForm/>
        </Card>
    );
};
