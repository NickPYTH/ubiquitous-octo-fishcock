import {UserOutlined} from "@ant-design/icons";
import {Avatar, Menu, MenuProps} from "antd";
import {useDispatch, useSelector} from "react-redux";
import {useLocation, useNavigate} from "react-router-dom";
import {clearSession, sessionApi} from "entities/session";
import {mediaUrl} from "shared/config/mediaUrl";
import {RootStateType} from "store/store";

export const Navbar = () => {
    const dispatch = useDispatch();
    const navigate = useNavigate();
    const location = useLocation();
    const user = useSelector((state: RootStateType) => state.session.user);
    const [logout] = sessionApi.useLogoutMutation();
    const selected = location.pathname.startsWith("/requirements")
        ? "requirements"
        : location.pathname.startsWith("/profile")
            ? "profile"
            : "audits";

    const onClick: MenuProps["onClick"] = (event) => {
        if (event.key === "audits") {
            navigate("/");
        }
        if (event.key === "requirements") {
            navigate("/requirements");
        }
        if (event.key === "profile") {
            navigate("/profile");
        }
        if (event.key === "logout") {
            logout()
                .unwrap()
                .catch(() => undefined)
                .finally(() => {
                    dispatch(clearSession());
                    navigate("/login");
                });
        }
    };

    return (
        <Menu
            id="navbar"
            mode="horizontal"
            selectedKeys={[selected]}
            onClick={onClick}
            items={[
                {key: "audits", label: "Проверки"},
                {key: "requirements", label: "Требования"},
                {
                    key: "profile",
                    style: {marginInlineStart: "auto"},
                    label: (
                        <span style={{display: "inline-flex", alignItems: "center", gap: 8}}>
                            <Avatar size="small" src={mediaUrl(user?.avatar)} icon={<UserOutlined/>}/>
                            Профиль
                        </span>
                    ),
                },
                {key: "logout", label: user ? `Выйти (${user.username})` : "Выйти"},
            ]}
        />
    );
};
