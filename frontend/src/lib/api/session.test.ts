import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createUnauthorizedHandler, singleFlight, tokens, type RetryableRequest } from './session';

function memoryStorage(): Storage {
    const data = new Map<string, string>();
    return {
        get length() {
            return data.size;
        },
        clear: () => data.clear(),
        getItem: (key) => data.get(key) ?? null,
        key: (index) => [...data.keys()][index] ?? null,
        removeItem: (key) => void data.delete(key),
        setItem: (key, value) => void data.set(key, value),
    };
}

function request(): RetryableRequest {
    return { headers: {} };
}

function setup(refresh: () => Promise<string>) {
    const retry = vi.fn(async (req: RetryableRequest) => req.headers.Authorization);
    const signOut = vi.fn();
    const handle = createUnauthorizedHandler({ refresh: vi.fn(refresh), retry, signOut });
    return { handle, retry, signOut };
}

beforeEach(() => {
    vi.stubGlobal('localStorage', memoryStorage());
    tokens.save({ access_token: 'old-access', refresh_token: 'refresh-1' });
});

afterEach(() => vi.unstubAllGlobals());

describe('singleFlight', () => {
    it('shares one call between concurrent callers and allows a new one afterwards', async () => {
        let calls = 0;
        const run = singleFlight(async () => ++calls);
        expect(await Promise.all([run(), run(), run()])).toEqual([1, 1, 1]);
        expect(await run()).toBe(2);
    });
});

describe('createUnauthorizedHandler', () => {
    it('refreshes once for parallel 401s and retries each request with the new token', async () => {
        const refresh = vi.fn(async () => 'new-access');
        const retry = vi.fn(async (req: RetryableRequest) => req.headers.Authorization);
        const handle = createUnauthorizedHandler({ refresh, retry, signOut: vi.fn() });

        const results = await Promise.all([handle(request(), 'e1'), handle(request(), 'e2')]);

        expect(refresh).toHaveBeenCalledTimes(1);
        expect(results).toEqual(['Bearer new-access', 'Bearer new-access']);
    });

    it('signs out when the refresh is rejected', async () => {
        const { handle, retry, signOut } = setup(async () => {
            throw new Error('401');
        });

        await expect(handle(request(), 'original')).rejects.toBe('original');
        expect(retry).not.toHaveBeenCalled();
        expect(signOut).toHaveBeenCalledOnce();
        expect(tokens.access()).toBeNull();
        expect(tokens.refresh()).toBeNull();
    });

    it('signs out instead of looping when the retried request is unauthorized again', async () => {
        const { handle, signOut } = setup(async () => 'new-access');
        const req = request();
        await handle(req, 'first');

        await expect(handle(req, 'second')).rejects.toBe('second');
        expect(signOut).toHaveBeenCalledOnce();
    });

    it('signs out straight away without a refresh token', async () => {
        tokens.clear();
        const { handle, signOut } = setup(async () => 'new-access');

        await expect(handle(request(), 'original')).rejects.toBe('original');
        expect(signOut).toHaveBeenCalledOnce();
    });
});
