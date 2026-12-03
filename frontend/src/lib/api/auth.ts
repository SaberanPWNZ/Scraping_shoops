import axios from 'axios';
import type { Schemas } from './types';
import { browser } from '$app/env';

const API_URL = browser
    ? (import.meta.env.VITE_API_URL || '/api/v1')
    : 'http://backend:8000/api/v1';

export type TokenResponse = Schemas['Token'];

export type RegisterPayload = Schemas['UserCreate'];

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
