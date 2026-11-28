import {RouteProps} from "react-router-dom";
import {AuditsPage} from "pages/audits";
import {ProfilePage} from "pages/profile";
import {RequirementsPage} from "pages/requirements";

export enum AppRoutes {
    AUDITS = "AUDITS",
    REQUIREMENTS = "REQUIREMENTS",
    PROFILE = "PROFILE",
}

export const RoutePath: Record<AppRoutes, string> = {
    [AppRoutes.AUDITS]: "/",
    [AppRoutes.REQUIREMENTS]: "/requirements",
    [AppRoutes.PROFILE]: "/profile",
};

export const routeConfig: Record<AppRoutes, RouteProps> = {
    [AppRoutes.AUDITS]: {
        path: RoutePath.AUDITS,
        element: <AuditsPage/>,
    },
    [AppRoutes.REQUIREMENTS]: {
        path: RoutePath.REQUIREMENTS,
        element: <RequirementsPage/>,
    },
    [AppRoutes.PROFILE]: {
        path: RoutePath.PROFILE,
        element: <ProfilePage/>,
    },
};
