import {Result} from "antd";
import {Route, BrowserRouter, Routes} from "react-router-dom";
import {LoginPage} from "pages/login";
import {RegisterPage} from "pages/register";
import {routeConfig} from "../routeConfig";
import {PrivateLayout} from "./PrivateLayout";
import {RequireAuth} from "./RequireAuth";

export const AppRouter = () => {
    return (
        <BrowserRouter>
            <Routes>
                <Route path="/login" element={<LoginPage/>}/>
                <Route path="/register" element={<RegisterPage/>}/>
                <Route element={<RequireAuth/>}>
                    <Route element={<PrivateLayout/>}>
                        {Object.values(routeConfig).map(({path, element}) => (
                            <Route key={String(path)} path={path} element={element}/>
                        ))}
                        <Route
                            path="*"
                            element={<Result status="404" title="404" subTitle="Страница не найдена"/>}
                        />
                    </Route>
                </Route>
            </Routes>
        </BrowserRouter>
    );
};
