import type { HandleClientError } from '@sveltejs/kit/hooks';
import { PUBLIC_SENTRY_DSN, PUBLIC_SENTRY_ENVIRONMENT } from '$app/env/public';
import { initMonitoring, reportError } from '#lib/monitoring.ts';

void initMonitoring(PUBLIC_SENTRY_DSN, PUBLIC_SENTRY_ENVIRONMENT);

export const handleError: HandleClientError = ({ kind, error }) => {
	if (kind === 'framework' && error.status === 404) return;
	reportError(error);
};
