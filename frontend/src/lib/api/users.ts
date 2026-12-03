import { api } from './client';
import type { Schemas } from './types';

export type UserProfile = Schemas['UserResponse'];

export type UserUpdate = Schemas['UserUpdate'];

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
