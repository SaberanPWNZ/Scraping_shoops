import { test, expect, loginAs, ADMIN } from './fixtures';

const IP = '203.0.113.77';

test.beforeEach(async ({ page }) => loginAs(page, ADMIN));

test('admin blocks and unblocks an IP, and both actions land in the audit log', async ({ page }) => {
	await page.goto('/admin/ip-blocks');
	await page.getByLabel('IP-адреса').fill(IP);
	await page.getByLabel('Причина').fill('e2e');
	await page.getByLabel('Строк').selectOption({ label: '24 години' });
	await page.getByRole('button', { name: 'Заблокувати' }).click();

	const row = page.getByRole('row').filter({ hasText: IP });
	await expect(row).toContainText('e2e');
	await expect(page.getByLabel('IP-адреса')).toHaveValue('');

	page.once('dialog', (dialog) => dialog.accept());
	await row.getByRole('button', { name: 'Розблокувати' }).click();
	await expect(row).toHaveCount(0);

	await page.goto('/admin/audit-logs');
	await page.getByLabel('Пошук').fill('ip-blocks');
	await page.getByLabel('Пошук').press('Enter');
	const entries = page.getByRole('row').filter({ hasText: '/ip-blocks' });
	await expect(entries.filter({ hasText: 'POST' }).first()).toBeVisible();
	await expect(entries.filter({ hasText: 'DELETE' }).first()).toBeVisible();

	await entries.first().getByRole('button', { name: 'Деталі' }).click();
	await expect(page.getByText('User-Agent:')).toBeVisible();

	await page.getByRole('button', { name: 'Скинути' }).click();
	await expect(page.getByLabel('Пошук')).toHaveValue('');
});

test('staff adds and removes a partner', async ({ page }) => {
	const name = `E2E Shop ${Date.now()}`;
	await page.goto('/partners');
	await page.getByRole('button', { name: '+ Додати' }).click();
	await page.getByPlaceholder('Назва партнера *').fill(name);
	await page.getByRole('button', { name: 'Створити' }).click();
	await expect(page.getByRole('heading', { name })).toBeVisible();
	await expect(page.getByPlaceholder('Назва партнера *')).toHaveCount(0);

	page.once('dialog', (dialog) => dialog.accept());
	await page.getByRole('button', { name: `Видалити партнера ${name}` }).click();
	await expect(page.getByRole('heading', { name })).toHaveCount(0);
});

test('users page switches between pending and all users', async ({ page }) => {
	await page.goto('/users');
	await expect(page.getByRole('tab', { name: /Очікують підтвердження/ })).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByText('pending@e2e.pricepulse.com.ua')).toBeVisible();
	await page.getByRole('tab', { name: 'Всі користувачі' }).click();
	await expect(page.getByRole('row').filter({ hasText: 'viewer@e2e.pricepulse.com.ua' })).toBeVisible();
});

test('task schedule warns when scheduled price refreshes are being skipped', async ({ page }) => {
	await page.route('**/api/v1/tasks/schedule', async (route) => {
		const response = await route.fetch();
		const body = await response.json();
		await route.fulfill({ response, json: { ...body, beat_active: false, refresh_skips: 3 } });
	});

	await page.goto('/tasks');
	await expect(page.getByText('Зайнятий')).toBeVisible();
	await expect(page.getByText('Пропущено оновлень поспіль: 3')).toBeVisible();
});

test('admin can ask to reset a stuck price refresh and sees why it was refused', async ({ page }) => {
	const startedAt = Date.now() - 25 * 60_000;
	const progress = {
		total: 10,
		done: 4,
		active: true,
		started_at: new Date(startedAt).toISOString(),
		auto_reset_at: new Date(startedAt + 90 * 60_000).toISOString(),
	};
	await page.route('**/api/v1/tasks/scrape-progress', (route) => route.fulfill({ json: progress }));
	await page.goto('/tasks');
	await expect(page.getByText('4 / 10')).toBeVisible();
	await expect(page.getByTestId('refresh-timing')).toHaveText(/Почато 25 хв тому · автоскидання після \d{2}:\d{2}/);

	page.once('dialog', (dialog) => {
		expect(dialog.message()).toContain('(4 / 10)');
		void dialog.accept();
	});
	const reset = page.waitForResponse('**/api/v1/tasks/refresh/reset');
	await page.getByRole('button', { name: 'Скинути завислий запуск' }).click();

	expect((await reset).status()).toBe(400);
	await expect(page.getByText('Немає незавершеного планового оновлення цін')).toBeVisible();
});

test('a reset refresh shows up in the task history right away', async ({ page }) => {
	let progress = { total: 10, done: 4, active: true, started_at: null, auto_reset_at: null };
	let history: object[] = [];
	await page.route('**/api/v1/tasks/scrape-progress', (route) => route.fulfill({ json: progress }));
	await page.route(/\/api\/v1\/tasks\/?(\?.*)?$/, (route) => route.fulfill({ json: history }));
	await page.route('**/api/v1/tasks/refresh/reset', (route) => {
		const now = new Date().toISOString();
		progress = { ...progress, active: false };
		history = [
			{
				id: 1,
				name: 'Скидання завислого оновлення цін',
				url: 'refresh-reset',
				status: 'reset',
				items_found: 4,
				error_message: `Скинуто вручну (${ADMIN}): тривав 40 хв, оброблено 4 / 10`,
				details_json: null,
				created_at: now,
				completed_at: now,
			},
		];
		return route.fulfill({ json: { total: 10, done: 4, active: false, started_at: null, auto_reset_at: null } });
	});

	await page.goto('/tasks');
	page.once('dialog', (dialog) => void dialog.accept());
	await page.getByRole('button', { name: 'Скинути завислий запуск' }).click();

	await expect(page.getByText('Скидання завислого оновлення цін')).toBeVisible();
	await expect(page.getByText('тривав 40 хв, оброблено 4 / 10')).toBeVisible();
	await expect(page.getByText('Скинуто', { exact: true })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Скинути завислий запуск' })).toHaveCount(0);
});
