import axios from 'axios';
import { browser } from '$app/environment';

const API_URL = browser
    ? (import.meta.env.VITE_API_URL || 'http://localhost:8002/api/v1')
    : 'http://backend:8000/api/v1';

export interface TokenResponse {
    access_token: string;
    refresh_token: string;
    token_type: string;
}

export interface RegisterPayload {
    email: string;
    password: string;
    first_name?: string;
    last_name?: string;
    user_phone?: string;
}

export const authApi = {
    login: (username: string, password: string) => {
        const form = new URLSearchParams();
        form.append('username', username);
        form.append('password', password);
        return axios.post<TokenResponse>(`${API_URL}/auth/login`, form, {
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        });
    },
    register: (data: RegisterPayload) =>
        axios.post(`${API_URL}/auth/register`, data),
};
