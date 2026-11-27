import React, {createContext, useCallback, useContext, useEffect, useRef, useState} from "react";
import {useSelector} from "react-redux";
import {RootStateType} from "store/store";

interface WebSocketContextType {
    sendMessage: (data: unknown) => boolean;
    isConnected: boolean;
    registerHandler: (type: string, handler: (data: unknown) => void) => () => void;
}

const WebSocketContext = createContext<WebSocketContextType | null>(null);

const WebSocketProvider: React.FC<{
    children: React.ReactNode;
    url: string;
    onConnectionChange?: (connected: boolean) => void;
}> = ({children, url, onConnectionChange}) => {
    const accessToken = useSelector((state: RootStateType) => state.session.accessToken);
    const socketRef = useRef<WebSocket | null>(null);
    const handlersRef = useRef<Map<string, ((data: unknown) => void)[]>>(new Map());
    const manualCloseRef = useRef(false);
    const [isConnected, setIsConnected] = useState(false);
    const reconnectAttemptsRef = useRef(0);
    const maxReconnectAttempts = 10;
    const reconnectInterval = 15000;

    const connect = useCallback(() => {
        if (!accessToken) {
            return;
        }
        if (
            socketRef.current?.readyState === WebSocket.OPEN ||
            socketRef.current?.readyState === WebSocket.CONNECTING
        ) {
            return;
        }

        const separator = url.includes("?") ? "&" : "?";
        const socket = new WebSocket(`${url}${separator}token=${encodeURIComponent(accessToken)}`);

        socket.onopen = () => {
            setIsConnected(true);
            reconnectAttemptsRef.current = 0;
            onConnectionChange?.(true);
        };

        socket.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                const type = typeof data?.type === "string" ? data.type : "";
                const typeHandlers = handlersRef.current.get(type) || [];
                typeHandlers.forEach((handler) => handler(data));
                const allHandlers = handlersRef.current.get("*") || [];
                allHandlers.forEach((handler) => handler(data));
            } catch (error) {
                console.error(error);
            }
        };

        socket.onclose = () => {
            setIsConnected(false);
            socketRef.current = null;
            onConnectionChange?.(false);
            if (manualCloseRef.current || !accessToken) {
                return;
            }
            if (reconnectAttemptsRef.current < maxReconnectAttempts) {
                reconnectAttemptsRef.current += 1;
                window.setTimeout(connect, reconnectInterval);
            }
        };

        socket.onerror = (error) => {
            console.error(error);
        };

        socketRef.current = socket;
    }, [accessToken, url, onConnectionChange]);

    useEffect(() => {
        if (!accessToken) {
            manualCloseRef.current = true;
            socketRef.current?.close();
            socketRef.current = null;
            setIsConnected(false);
            return;
        }
        manualCloseRef.current = false;
        connect();
        return () => {
            manualCloseRef.current = true;
            socketRef.current?.close();
            socketRef.current = null;
        };
    }, [accessToken, connect]);

    const registerHandler = useCallback((type: string, handler: (data: unknown) => void) => {
        if (!handlersRef.current.has(type)) {
            handlersRef.current.set(type, []);
        }
        handlersRef.current.get(type)!.push(handler);
        return () => {
            const typeHandlers = handlersRef.current.get(type);
            if (!typeHandlers) {
                return;
            }
            const index = typeHandlers.indexOf(handler);
            if (index > -1) {
                typeHandlers.splice(index, 1);
            }
        };
    }, []);

    const sendMessage = useCallback((data: unknown) => {
        if (socketRef.current?.readyState === WebSocket.OPEN) {
            socketRef.current.send(JSON.stringify(data));
            return true;
        }
        return false;
    }, []);

    return (
        <WebSocketContext.Provider value={{sendMessage, isConnected, registerHandler}}>
            {children}
        </WebSocketContext.Provider>
    );
};

export const useWebSocket = () => {
    const context = useContext(WebSocketContext);
    if (!context) {
        throw new Error("useWebSocket must be used within WebSocketProvider");
    }
    return context;
};

export default WebSocketProvider;
