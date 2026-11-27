import {Spin} from "antd";
import {ReactNode, useEffect, useState} from "react";
import {useDispatch} from "react-redux";
import {clearSession, sessionApi, SessionPayload, setSession} from "entities/session";

type Props = {
    children: ReactNode;
};

let refreshOnce: Promise<SessionPayload | null> | null = null;

function bootstrapSession(refresh: () => Promise<SessionPayload>): Promise<SessionPayload | null> {
    if (!refreshOnce) {
        refreshOnce = refresh().catch(() => null);
    }
    return refreshOnce;
}

export const SessionProvider = ({children}: Props) => {
    const dispatch = useDispatch();
    const [refresh] = sessionApi.useRefreshMutation();
    const [ready, setReady] = useState(false);

    useEffect(() => {
        let active = true;
        bootstrapSession(() => refresh().unwrap()).then((data) => {
            if (!active) {
                return;
            }
            if (data) {
                dispatch(setSession(data));
            } else {
                dispatch(clearSession());
            }
            setReady(true);
        });
        return () => {
            active = false;
        };
    }, [dispatch, refresh]);

    if (!ready) {
        return (
            <div style={{display: "flex", minHeight: "100vh", alignItems: "center", justifyContent: "center"}}>
                <Spin size="large"/>
            </div>
        );
    }
    return <>{children}</>;
};
