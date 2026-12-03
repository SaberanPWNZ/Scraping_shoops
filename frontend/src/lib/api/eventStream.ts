export function createSseParser(onData: (data: string) => void) {
    let buffer = '';
    return (chunk: string) => {
        buffer += chunk.replace(/\r\n?/g, '\n');
        let boundary: number;
        while ((boundary = buffer.indexOf('\n\n')) !== -1) {
            const block = buffer.slice(0, boundary);
            buffer = buffer.slice(boundary + 2);
            const data = block
                .split('\n')
                .filter((line) => line.startsWith('data:'))
                .map((line) => line.slice(5).replace(/^ /, ''));
            if (data.length) onData(data.join('\n'));
        }
    };
}

export interface EventStreamOptions {
    token: string | null;
    signal: AbortSignal;
    onData: (data: string) => void;
}

export async function streamEvents(url: string, { token, signal, onData }: EventStreamOptions): Promise<void> {
    const response = await fetch(url, {
        headers: { Accept: 'text/event-stream', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
        signal,
    });
    if (!response.ok || !response.body) throw new Error(`Event stream failed: ${response.status}`);

    const parse = createSseParser(onData);
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    for (;;) {
        const { value, done } = await reader.read();
        if (done) return;
        parse(value);
    }
}
