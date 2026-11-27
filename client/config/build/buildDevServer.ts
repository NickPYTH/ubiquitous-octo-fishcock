import {BuildOptions} from "./types/config";
import type { Configuration as DevServerConfiguration } from "webpack-dev-server";

export function buildDevServer(options: BuildOptions): DevServerConfiguration {
    return {
        port: options.port,
        open: true,
        historyApiFallback: true,
        hot: true,
        proxy: {
            "/media": {
                target: "http://127.0.0.1:8000",
                changeOrigin: true,
            },
        },
    }
}

