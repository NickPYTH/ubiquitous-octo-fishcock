import {Spin} from "antd";
import {ReactNode, useEffect, useState} from "react";
import {useDispatch} from "react-redux";
import {clearSession, SessionPayload, setSession} from "entities/session";
import {host} from "shared/config/constants";

type Props = {
    children: ReactNode;
};

let refreshOnce: Promise<SessionPayload | null> | null = null;

function bootstrapSession(): Promise<SessionPayload | null> {
    if (!refreshOnce) {
        refreshOnce = fetch(`${host}/api/auth/refresh`, {
            method: "POST",
            credentials: "include",
            headers: {
                "Content-Type": "application/json",
                "X-Requested-With": "XMLHttpRequest",
            },
        }).then(async (response) => {
            if (!response.ok) {
                return null;
            }
            return response.json() as Promise<SessionPayload>;
        }).catch(() => null);
    }
    return refreshOnce;
}

export const SessionProvider = ({children}: Props) => {
    const dispatch = useDispatch();
    const [ready, setReady] = useState(false);

    useEffect(() => {
        let active = true;
        bootstrapSession().then((data) => {
            if (!active) {
                return;
            }
            if (data?.access && data.user) {
                dispatch(setSession(data));
            } else {
                dispatch(clearSession());
            }
            setReady(true);
        });
        return () => {
            active = false;
        };
    }, [dispatch]);

    if (!ready) {
        return (
            <div style={{display: "flex", minHeight: "100vh", alignItems: "center", justifyContent: "center"}}>
                <Spin size="large"/>
            </div>
        );
    }
    return <>{children}</>;
};
