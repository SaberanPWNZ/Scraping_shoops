import { afterEach, describe, expect, it, vi } from 'vitest';
import { createSseParser, streamEvents } from './eventStream';

describe('createSseParser', () => {
    it('emits events split across chunks and ignores non-data lines', () => {
        const seen: string[] = [];
        const parse = createSseParser((data) => seen.push(data));

        parse('data: {"done":1}\n\ndata: {"do');
        parse('ne":2}\r\n\r\n: keepalive\n\nevent: x\ndata: a\ndata: b\n\n');

        expect(seen).toEqual(['{"done":1}', '{"done":2}', 'a\nb']);
    });
});

describe('streamEvents', () => {
    afterEach(() => vi.unstubAllGlobals());

    it('sends the token in the Authorization header, not the URL', async () => {
        const fetchMock = vi.fn().mockResolvedValue(new Response('data: 1\n\n'));
        vi.stubGlobal('fetch', fetchMock);
        const seen: string[] = [];

        await streamEvents('/api/v1/items/scrape-progress', {
            token: 'abc',
            signal: new AbortController().signal,
            onData: (d) => seen.push(d),
        });

        const [url, init] = fetchMock.mock.calls[0];
        expect(url).toBe('/api/v1/items/scrape-progress');
        expect(init.headers.Authorization).toBe('Bearer abc');
        expect(seen).toEqual(['1']);
    });

    it('rejects on an unauthorized response', async () => {
        vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('', { status: 401 })));

        await expect(
            streamEvents('/x', { token: 'bad', signal: new AbortController().signal, onData: () => {} })
        ).rejects.toThrow('401');
    });
});
