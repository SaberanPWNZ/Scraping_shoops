const ACCESS_KEY = 'token';
const REFRESH_KEY = 'refresh_token';

export interface TokenPair {
    access_token: string;
    refresh_token: string;
}

function storage(): Storage | null {
    return typeof localStorage === 'undefined' ? null : localStorage;
}

export const tokens = {
    access: () => storage()?.getItem(ACCESS_KEY) ?? null,
    refresh: () => storage()?.getItem(REFRESH_KEY) ?? null,
    save(pair: TokenPair) {
        storage()?.setItem(ACCESS_KEY, pair.access_token);
        storage()?.setItem(REFRESH_KEY, pair.refresh_token);
    },
    clear() {
        storage()?.removeItem(ACCESS_KEY);
        storage()?.removeItem(REFRESH_KEY);
    },
};

export function singleFlight<T>(task: () => Promise<T>): () => Promise<T> {
    let pending: Promise<T> | null = null;
    return () => (pending ??= task().finally(() => (pending = null)));
}

export interface RetryableRequest {
    headers: { Authorization?: unknown } & Record<string, unknown>;
    _retried?: boolean;
}

interface UnauthorizedDeps<R extends RetryableRequest> {
    refresh: () => Promise<string>;
    retry: (request: R) => Promise<unknown>;
    signOut: () => void;
}

export function createUnauthorizedHandler<R extends RetryableRequest>(deps: UnauthorizedDeps<R>) {
    const refreshOnce = singleFlight(deps.refresh);

    return async (request: R | undefined, error: unknown): Promise<unknown> => {
        if (request && !request._retried && tokens.refresh()) {
            request._retried = true;
            let access: string | null = null;
            try {
                access = await refreshOnce();
            } catch {
                access = null;
            }
            if (access) {
                request.headers.Authorization = `Bearer ${access}`;
                return deps.retry(request);
            }
        }
        tokens.clear();
        deps.signOut();
        throw error;
    };
}
