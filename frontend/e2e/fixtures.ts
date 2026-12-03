import { test as base, expect, type Page } from '@playwright/test';

export const PASSWORD = 'E2e-Passw0rd!';
export const ADMIN = 'admin@e2e.pricepulse.com.ua';
export const VIEWER = 'viewer@e2e.pricepulse.com.ua';
export const PENDING = 'pending@e2e.pricepulse.com.ua';

export async function login(page: Page, email: string, password = PASSWORD) {
	await page.goto('/login');
	await page.getByPlaceholder('Електронна пошта').fill(email);
	await page.getByPlaceholder('Пароль').fill(password);
	await page.getByRole('button', { name: 'Увійти' }).click();
}

export async function loginAs(page: Page, email: string) {
	await login(page, email);
	await expect(page).toHaveURL('/');
}

export const test = base.extend<{ pageErrors: string[] }>({
	pageErrors: [
		async ({ page }, use) => {
			const errors: string[] = [];
			page.on('pageerror', (error) => errors.push(error.message));
			page.on('console', (message) => {
				if (message.type() === 'error' && message.text().includes('Content Security Policy')) {
					errors.push(message.text());
				}
			});
			await use(errors);
			expect(errors, 'uncaught errors in the page').toEqual([]);
		},
		{ auto: true }
	]
});

export { expect };
