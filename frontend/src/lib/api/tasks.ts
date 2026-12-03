import { api } from './client';
import type { Schemas } from './types';

export interface TaskDetail {
    article: string;
    name: string;
}

export interface TaskSkipped {
    row: number;
    error: string;
}

export interface TaskDetailsJson {
    items_created: TaskDetail[];
    items_updated: TaskDetail[];
    items_skipped: TaskSkipped[];
    errors: string[];
}

export interface Task {
    id: number;
    name: string;
    url: string;
    status: string;
    items_found: number;
    error_message: string | null;
    details_json: TaskDetailsJson | null;
    created_at: string;
    completed_at: string | null;
}

export type ImportResult = Schemas['ImportResult'];

export type ScheduleItem = Schemas['ScheduleItemOut'];

export type OldestLinkInfo = Schemas['OldestLinkInfo'];

export type Schedule = Schemas['ScheduleOut'];

export type ScrapeProgress = Schemas['ScrapeProgress'];

export const tasksApi = {
    list: (skip = 0, limit = 50) =>
        api.get<Task[]>(`/tasks/?skip=${skip}&limit=${limit}`),
    get: (id: number) =>
        api.get<Task>(`/tasks/${id}`),
    importSheets: () =>
        api.post<ImportResult>('/tasks/import-sheets', {}),
    scrapeAll: () =>
        api.post<Task>('/tasks/scrape-all'),
    delete: (id: number) =>
        api.delete(`/tasks/${id}`),
    getSchedule: () =>
        api.get<Schedule>('/tasks/schedule'),
    resetStuckRefresh: () =>
        api.post<ScrapeProgress>('/tasks/refresh/reset'),
    getScrapeProgress: (runId?: string | null) =>
        api.get<ScrapeProgress>('/tasks/scrape-progress', { params: runId ? { run_id: runId } : undefined }),
};
