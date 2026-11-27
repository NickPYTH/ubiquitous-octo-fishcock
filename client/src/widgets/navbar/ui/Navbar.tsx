import {Menu, MenuProps} from "antd";
import {useDispatch, useSelector} from "react-redux";
import {useLocation, useNavigate} from "react-router-dom";
import {clearSession, sessionApi} from "entities/session";
import {RootStateType} from "store/store";

export const Navbar = () => {
    const dispatch = useDispatch();
    const navigate = useNavigate();
    const location = useLocation();
    const user = useSelector((state: RootStateType) => state.session.user);
    const [logout] = sessionApi.useLogoutMutation();
    const selected = location.pathname.startsWith("/profile") ? "profile" : "home";

    const onClick: MenuProps["onClick"] = (event) => {
        if (event.key === "home") {
            navigate("/");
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
                {key: "home", label: "Главная"},
                {key: "profile", label: "Профиль", style: {marginInlineStart: "auto"}},
                {key: "logout", label: user ? `Выйти (${user.username})` : "Выйти"},
            ]}
        />
    );
};
