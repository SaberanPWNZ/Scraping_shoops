import axios, { type InternalAxiosRequestConfig } from 'axios';
import { browser } from '$app/env';
import { createUnauthorizedHandler, tokens, type TokenPair } from './session';

const API_URL = browser
    ? (import.meta.env.VITE_API_URL || '/api/v1')
    : 'http://backend:8000/api/v1';

export const api = axios.create({
    baseURL: API_URL,
    headers: {
        'Content-Type': 'application/json'
    }
});

api.interceptors.request.use(config => {
    if (browser) {
        const token = tokens.access();
        if (token) {
            config.headers.Authorization = `Bearer ${token}`;
        }
    }
    return config;
});

type RetryableConfig = InternalAxiosRequestConfig & { _retried?: boolean };

const handleUnauthorized = createUnauthorizedHandler<RetryableConfig>({
    async refresh() {
        const { data } = await axios.post<TokenPair>(`${API_URL}/auth/refresh`, {
            refresh_token: tokens.refresh(),
        });
        tokens.save(data);
        return data.access_token;
    },
    retry: (config) => api(config),
    signOut: () => {
        window.location.href = '/login';
    },
});

api.interceptors.response.use(
    response => response,
    error => {
        if (error.response?.status === 401 && browser) {
            return handleUnauthorized(error.config as RetryableConfig | undefined, error);
        }
        return Promise.reject(error);
    }
);

export function apiErrorMessage(error: unknown, fallback: string): string {
    if (axios.isAxiosError(error)) {
        const detail = error.response?.data?.detail;
        if (typeof detail === 'string' && detail) return detail;
    }
    return fallback;
}
