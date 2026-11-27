import {RouteProps} from "react-router-dom";
import {HomePage} from "pages/home";
import {ProfilePage} from "pages/profile";

export enum AppRoutes {
    HOME = "HOME",
    PROFILE = "PROFILE",
}

export const RoutePath: Record<AppRoutes, string> = {
    [AppRoutes.HOME]: "/",
    [AppRoutes.PROFILE]: "/profile",
};

export const routeConfig: Record<AppRoutes, RouteProps> = {
    [AppRoutes.HOME]: {
        path: RoutePath.HOME,
        element: <HomePage/>,
    },
    [AppRoutes.PROFILE]: {
        path: RoutePath.PROFILE,
        element: <ProfilePage/>,
    },
};
