import { test, expect, loginAs, ADMIN, VIEWER } from './fixtures';

const ADMIN_ONLY = ['Користувачі', 'Журнал дій', 'Заблоковані IP'];

test('admin sees admin sections', async ({ page }) => {
	await loginAs(page, ADMIN);
	const nav = page.locator('header nav').first();
	for (const label of ADMIN_ONLY) await expect(nav.getByRole('link', { name: label })).toBeVisible();
	await page.goto('/users');
	await expect(page.getByRole('heading', { name: 'Користувачі' })).toBeVisible();
});

test('viewer has no admin sections and cannot open them by url', async ({ page }) => {
	await loginAs(page, VIEWER);
	const nav = page.locator('header nav').first();
	await expect(nav.getByRole('link', { name: 'Товари' })).toBeVisible();
	for (const label of ADMIN_ONLY) await expect(nav.getByRole('link', { name: label })).toHaveCount(0);
	await page.goto('/users');
	await expect(page).toHaveURL('/');
});

test('viewer sees a running price refresh but cannot reset it', async ({ page }) => {
	await loginAs(page, VIEWER);
	await page.route('**/api/v1/tasks/scrape-progress', (route) =>
		route.fulfill({ json: { total: 10, done: 4, active: true } })
	);
	await page.goto('/tasks');
	await expect(page.getByText('4 / 10')).toBeVisible();
	await expect(page.getByRole('button', { name: 'Скинути завислий запуск' })).toHaveCount(0);
});
