import type { HandleClientError } from '@sveltejs/kit';
import { env } from '$env/dynamic/public';
import { initMonitoring, reportError } from '$lib/monitoring';

void initMonitoring(env.PUBLIC_SENTRY_DSN, env.PUBLIC_SENTRY_ENVIRONMENT);

export const handleError: HandleClientError = ({ error, status }) => {
	if (status !== 404) reportError(error);
};
