import {Alert, Spin} from "antd";
import {useCallback, useEffect, useRef, useState} from "react";
import {useDispatch} from "react-redux";
import {useNavigate} from "react-router-dom";
import {sessionApi, setSession, TelegramLoginPayload} from "entities/session";
import {host} from "shared/config/constants";
import {errorDetail} from "shared/api/errorText";

type TelegramWindow = Window & {
    __hakatonTelegramAuth?: (user: TelegramLoginPayload) => void;
};

export const TelegramLoginButton = () => {
    const dispatch = useDispatch();
    const navigate = useNavigate();
    const holderRef = useRef<HTMLDivElement>(null);
    const [telegramLogin] = sessionApi.useTelegramLoginMutation();
    const [botUsername, setBotUsername] = useState<string | null>(null);
    const [hint, setHint] = useState<string | null>(null);
    const [error, setError] = useState("");

    useEffect(() => {
        let active = true;
        fetch(`${host}/api/auth/telegram/config`)
            .then((response) => {
                if (!response.ok) {
                    throw new Error("config");
                }
                return response.json() as Promise<{bot_username?: string}>;
            })
            .then((data) => {
                if (!active) {
                    return;
                }
                const username = data.bot_username?.trim() ?? "";
                setBotUsername(username);
                setHint(username ? null : "Вход через Telegram включится, когда на сервере будут заданы TELEGRAM_BOT_USERNAME и TELEGRAM_BOT_TOKEN.");
            })
            .catch(() => {
                if (!active) {
                    return;
                }
                setBotUsername("");
                setHint("Не удалось получить настройки Telegram");
            });
        return () => {
            active = false;
        };
    }, []);

    const onAuth = useCallback((user: TelegramLoginPayload) => {
        setError("");
        telegramLogin(user)
            .unwrap()
            .then((data) => {
                dispatch(setSession(data));
                navigate("/");
            })
            .catch((caught) => {
                setError(errorDetail(caught, "Не удалось войти через Telegram"));
            });
    }, [dispatch, navigate, telegramLogin]);

    useEffect(() => {
        const holder = holderRef.current;
        if (!holder || !botUsername) {
            return;
        }
        const telegramWindow = window as TelegramWindow;
        telegramWindow.__hakatonTelegramAuth = onAuth;
        const script = document.createElement("script");
        script.async = true;
        script.src = "https://telegram.org/js/telegram-widget.js?22";
        script.setAttribute("data-telegram-login", botUsername);
        script.setAttribute("data-size", "large");
        script.setAttribute("data-onauth", "__hakatonTelegramAuth(user)");
        script.setAttribute("data-request-access", "write");
        holder.appendChild(script);
        return () => {
            holder.replaceChildren();
            delete telegramWindow.__hakatonTelegramAuth;
        };
    }, [botUsername, onAuth]);

    if (botUsername === null && hint === null) {
        return <Spin/>;
    }

    return (
        <div>
            {error && <Alert type="error" showIcon message={error} style={{marginBottom: 16}}/>}
            {!botUsername && hint && <Alert type="info" showIcon message={hint}/>}
            <div ref={holderRef}/>
            {botUsername && (
                <div style={{marginTop: 8, color: "#8c8c8c"}}>
                    Если виджет не появился, проверьте доступ к telegram.org.
                </div>
            )}
        </div>
    );
};
