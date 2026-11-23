import { api } from './client';

export interface UserProfile {
    id: number;
    email: string;
    username: string | null;
    first_name: string | null;
    last_name: string | null;
    user_phone: string | null;
    telegram_id: string | null;
    is_active: boolean;
    is_approved: boolean;
    is_staff: boolean;
    is_superuser: boolean;
    created_at: string;
    updated_at: string;
    last_login: string | null;
}

export interface UserUpdate {
    email?: string;
    username?: string;
    first_name?: string;
    last_name?: string;
    user_phone?: string;
    telegram_id?: string;
}

export const usersApi = {
    me: () => api.get<UserProfile>('/users/me'),
    updateMe: (data: UserUpdate) => api.put<UserProfile>('/users/me', data),
    list: () => api.get<UserProfile[]>('/users/'),
    listPending: () => api.get<UserProfile[]>('/users/pending'),
    approve: (id: number) => api.post<UserProfile>(`/users/${id}/approve`),
    setStaff: (id: number, isStaff: boolean) =>
        api.put<UserProfile>(`/users/${id}/staff`, { is_staff: isStaff }),
    reject: (id: number) => api.post(`/users/${id}/reject`),
    deleteUser: (id: number) => api.delete(`/users/${id}`),
};
