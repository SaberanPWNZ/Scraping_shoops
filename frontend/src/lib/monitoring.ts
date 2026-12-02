import type { Breadcrumb, ErrorEvent } from '@sentry/svelte';

type Reporter = { captureException(error: unknown): string };

let reporter: Reporter | null = null;

const KEPT_HEADERS = new Set(['user-agent', 'referer', 'accept', 'content-type']);

export function stripQuery(url: string): string {
	const cut = url.search(/[?#]/);
	return cut === -1 ? url : url.slice(0, cut);
}

export function scrubEvent(event: ErrorEvent): ErrorEvent {
	delete event.user;
	const request = event.request;
	if (request) {
		delete request.cookies;
		delete request.data;
		delete request.query_string;
		if (request.url) request.url = stripQuery(request.url);
		if (request.headers) {
			request.headers = Object.fromEntries(
				Object.entries(request.headers).filter(([name]) => KEPT_HEADERS.has(name.toLowerCase()))
			);
		}
	}
	return event;
}

export function scrubBreadcrumb(breadcrumb: Breadcrumb): Breadcrumb {
	const data = breadcrumb.data;
	if (data) {
		for (const key of ['url', 'from', 'to']) {
			if (typeof data[key] === 'string') data[key] = stripQuery(data[key]);
		}
	}
	return breadcrumb;
}

export async function initMonitoring(dsn: string | undefined, environment: string | undefined) {
	if (!dsn) return false;
	const { init, captureException } = await import('@sentry/svelte');
	init({
		dsn,
		environment: environment || 'production',
		beforeSend: scrubEvent,
		beforeBreadcrumb: scrubBreadcrumb
	});
	reporter = { captureException };
	return true;
}

export function reportError(error: unknown): void {
	reporter?.captureException(error);
}
