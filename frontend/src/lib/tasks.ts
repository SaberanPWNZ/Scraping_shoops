export interface TaskStatusView {
    label: string;
    badge: string;
    ring: string;
    note: string;
}

const STATUSES: Record<string, TaskStatusView> = {
    completed: { label: 'Завершено', badge: 'bg-emerald-900/60 text-emerald-300', ring: 'ring-2 ring-emerald-500', note: 'text-red-400' },
    running: { label: 'Виконується', badge: 'bg-blue-900/60 text-blue-300', ring: 'ring-2 ring-blue-400', note: 'text-red-400' },
    failed: { label: 'Помилка', badge: 'bg-red-900/60 text-red-300', ring: 'ring-2 ring-red-400', note: 'text-red-400' },
    pending: { label: 'Очікує', badge: 'bg-yellow-900/60 text-yellow-300', ring: 'ring-2 ring-yellow-400', note: 'text-red-400' },
    skipped: { label: 'Пропущено', badge: 'bg-slate-700/60 text-slate-300', ring: 'ring-1 ring-slate-500', note: 'text-slate-400' },
    reset: { label: 'Скинуто', badge: 'bg-amber-900/60 text-amber-300', ring: 'ring-2 ring-amber-500', note: 'text-amber-400' },
};

const UNKNOWN = { badge: 'bg-slate-800 text-slate-300', ring: 'ring-1 ring-slate-600', note: 'text-slate-400' };

export function taskStatus(status: string): TaskStatusView {
    return STATUSES[status] ?? { label: status, ...UNKNOWN };
}
