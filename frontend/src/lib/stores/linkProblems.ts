import { writable, derived } from 'svelte/store';
import { partnersApi, type LinkProblem } from '#lib/api/partners.ts';

function createLinkProblemsStore() {
    const { subscribe, set } = writable<LinkProblem[]>([]);

    return {
        subscribe,
        async load() {
            try {
                const res = await partnersApi.problemLinks();
                set(res.data);
            } catch {}
        },
        clear: () => set([]),
    };
}

export const linkProblems = createLinkProblemsStore();

export const failingLinkCount = derived(
    linkProblems,
    ($p) => $p.filter((l) => l.health === 'failing').length,
);
