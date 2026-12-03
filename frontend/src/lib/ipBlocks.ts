export const BLOCK_DURATIONS = [
    { value: 'permanent', label: 'Назавжди' },
    { value: '1', label: '1 година' },
    { value: '24', label: '24 години' },
    { value: '168', label: '7 днів' },
] as const;

export type BlockDuration = (typeof BLOCK_DURATIONS)[number]['value'];

export type BlockState = 'permanent' | 'expired' | 'active';

const HOUR_MS = 3_600_000;

export function expiresAt(duration: BlockDuration, now = Date.now()): string | undefined {
    if (duration === 'permanent') return undefined;
    return new Date(now + Number(duration) * HOUR_MS).toISOString();
}

export function blockState(expires: string | null, now = Date.now()): BlockState {
    if (!expires) return 'permanent';
    return new Date(expires).getTime() < now ? 'expired' : 'active';
}
