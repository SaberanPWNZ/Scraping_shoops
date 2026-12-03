import { apiErrorMessage } from '#lib/api/client.ts';
import { writable } from 'svelte/store';
import { tasksApi, type Task, type ImportResult, type Schedule, type ScrapeProgress } from '#lib/api/tasks.ts';

interface TasksState {
    tasks: Task[];
    schedule: Schedule | null;
    scrapeProgress: ScrapeProgress | null;
    loading: boolean;
    importing: boolean;
    error: string | null;
    importResult: ImportResult | null;
}

function createTasksStore() {
    const { subscribe, update } = writable<TasksState>({
        tasks: [],
        schedule: null,
        scrapeProgress: null,
        loading: false,
        importing: false,
        error: null,
        importResult: null,
    });

    async function loadProgress() {
        try {
            const res = await tasksApi.getScrapeProgress();
            update(s => ({ ...s, scrapeProgress: res.data }));
        } catch {
            update(s => ({ ...s, scrapeProgress: null }));
        }
    }

    return {
        subscribe,
        async load() {
            update(s => ({ ...s, loading: true, error: null }));
            try {
                const [tasksRes, scheduleRes] = await Promise.all([
                    tasksApi.list(),
                    tasksApi.getSchedule(),
                ]);
                update(s => ({ ...s, tasks: tasksRes.data, schedule: scheduleRes.data, loading: false }));
            } catch (e) {
                update(s => ({
                    ...s,
                    loading: false,
                    error: apiErrorMessage(e, 'Не вдалось завантажити завдання'),
                }));
            }
        },
        async importSheets() {
            update(s => ({ ...s, importing: true, error: null, importResult: null }));
            try {
                const res = await tasksApi.importSheets();
                update(s => ({ ...s, importing: false, importResult: res.data }));
                await this.load();
                return res.data;
            } catch (e) {
                update(s => ({
                    ...s,
                    importing: false,
                    error: apiErrorMessage(e, 'Імпорт не вдався'),
                }));
                throw e;
            }
        },
        async scrapeAll() {
            update(s => ({ ...s, loading: true, error: null }));
            try {
                const res = await tasksApi.scrapeAll();
                update(s => ({
                    ...s,
                    tasks: [res.data, ...s.tasks],
                    loading: false,
                }));
            } catch (e) {
                update(s => ({
                    ...s,
                    loading: false,
                    error: apiErrorMessage(e, 'Не вдалось запустити парсинг'),
                }));
            }
        },
        async deleteTask(id: number) {
            await tasksApi.delete(id);
            update(s => ({ ...s, tasks: s.tasks.filter(t => t.id !== id) }));
        },
        async resetStuckRefresh() {
            try {
                await tasksApi.resetStuckRefresh();
                update(s => ({ ...s, error: null }));
            } catch (e) {
                update(s => ({ ...s, error: apiErrorMessage(e, 'Не вдалось скинути оновлення') }));
            }
            await loadProgress();
        },
        loadProgress,
    };
}

export const tasksStore = createTasksStore();
