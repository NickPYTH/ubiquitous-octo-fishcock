import React from "react";
import "./index.scss";
import {ReduxProvider} from "app/providers/ReduxProvider";
import {AntdProvider} from "app/providers/AntdProvider";
import {NotificationProvider} from "app/providers/NotificationProvider";
import {SessionProvider} from "app/providers/SessionProvider";
import {WebSocketProvider} from "app/providers/WebSocketProvider";
import {AppRouter} from "app/router";
import {muiLicenseKey} from "shared/config/env";
import {wsHost} from "shared/config/constants";
import {createRoot} from "react-dom/client";
import {LicenseInfo} from "@mui/x-license";

if (muiLicenseKey) {
    LicenseInfo.setLicenseKey(muiLicenseKey);
}

const container = document.getElementById("root");
const root = createRoot(container!);

root.render(
    <React.StrictMode>
        <ReduxProvider>
            <AntdProvider>
                <NotificationProvider>
                    <SessionProvider>
                        <WebSocketProvider
                            url={`${wsHost}/ws/updates/`}
                            onConnectionChange={(connected) => {
                                console.log(connected ? "Соединение установлено" : "Соединение потеряно");
                            }}
                        >
                            <AppRouter/>
                        </WebSocketProvider>
                    </SessionProvider>
                </NotificationProvider>
            </AntdProvider>
        </ReduxProvider>
    </React.StrictMode>
);
