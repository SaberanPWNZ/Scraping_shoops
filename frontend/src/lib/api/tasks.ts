import { api } from './client';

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

export interface ImportResult {
    task_id: number;
    total_rows: number;
    created: number;
    updated: number;
    skipped: number;
    errors: string[];
}

export interface ScheduleItem {
    name: string;
    task: string;
    schedule: string;
}

export interface OldestLinkInfo {
    item_name: string;
    partner_name: string;
    url: string;
    last_checked: string | null;
}

export interface Schedule {
    beat_active: boolean;
    schedules: ScheduleItem[];
    total_links: number;
    last_price_check: string | null;
    oldest_price_check: string | null;
    oldest_link: OldestLinkInfo | null;
}

export interface ScrapeProgress {
    total: number;
    done: number;
    active: boolean;
}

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
    getScrapeProgress: () =>
        api.get<ScrapeProgress>('/tasks/scrape-progress'),
};
