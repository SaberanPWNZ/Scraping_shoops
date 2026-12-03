import adapter from '@sveltejs/adapter-node';
import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
import { loadEnv } from 'vite';
import { defineConfig } from 'vitest/config';

type CspDirectives = NonNullable<NonNullable<NonNullable<Parameters<typeof sveltekit>[0]>['csp']>['directives']>;
type ConnectSources = NonNullable<CspDirectives['connect-src']>;

function originOf(url: string | undefined): string[] {
	if (!url) return [];
	try {
		return [new URL(url).origin];
	} catch {
		return [];
	}
}

function connectSources(env: Record<string, string>): ConnectSources {
	const extra = (env.CSP_CONNECT_SRC ?? 'https://*.sentry.io').split(/[\s,]+/).filter(Boolean);
	return [...new Set(['self', ...originOf(env.VITE_API_URL), ...extra])] as ConnectSources;
}

export default defineConfig(({ mode }) => {
	const env = loadEnv(mode, process.cwd(), '');

	return {
		plugins: [
			tailwindcss(),
			sveltekit({
				adapter: adapter({
					out: 'build'
				}),
				csp: {
					mode: 'auto',
					directives: {
						'default-src': ['self'],
						'script-src': ['self'],
						'style-src': ['self', 'unsafe-inline'],
						'img-src': ['self', 'data:', 'https:'],
						'font-src': ['self', 'data:'],
						'connect-src': connectSources(env),
						'object-src': ['none'],
						'base-uri': ['self'],
						'form-action': ['self'],
						'frame-ancestors': ['self']
					}
				}
			})
		],
		server: {
			port: 5173,
			proxy: {
				'/api': {
					target: 'http://localhost:8002',
					changeOrigin: true
				}
			}
		},
		test: {
			include: ['src/**/*.test.ts'],
			environment: 'node'
		}
	};
});
