import { defineEnvVars } from '@sveltejs/kit/env';

const optional = (value: string | undefined) => value || undefined;

export const variables = defineEnvVars({
	PUBLIC_SENTRY_DSN: { public: true, schema: optional },
	PUBLIC_SENTRY_ENVIRONMENT: { public: true, schema: optional },
	PUBLIC_FESTIVE_THEME: { public: true, schema: optional },
	PUBLIC_FESTIVE_SOUND_VOLUME: { public: true, schema: optional }
});
