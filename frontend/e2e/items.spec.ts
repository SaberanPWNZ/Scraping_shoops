import { test, expect, loginAs, VIEWER } from './fixtures';

test.beforeEach(async ({ page }) => loginAs(page, VIEWER));

test('item list opens an item with its price chart and partner prices', async ({ page }) => {
	await page.goto('/items');
	await expect(page.getByRole('row').filter({ hasText: 'CTL-' })).toHaveCount(2);
	await expect(page.getByRole('row').filter({ hasText: 'XP-D01' })).toHaveCount(1);

	await page.getByText('Wacom Intuos S').click();
	await expect(page).toHaveURL(/\/items\/\d+$/);
	await expect(page.getByRole('heading', { name: 'Wacom Intuos S' })).toBeVisible();
	await expect(page.getByText('РРЦ: 4 999 ₴')).toBeVisible();

	await expect(page.getByText('Динаміка цін')).toBeVisible();
	await expect(page.locator('canvas').first()).toBeVisible();
	await expect(page.getByTestId('rrp-changes')).toContainText('4 999 ₴');
	for (const period of ['30д', '180д', '1р']) {
		await page.getByRole('button', { name: period, exact: true }).click();
		await expect(page.locator('canvas').first()).toBeVisible();
	}
	for (const partner of ['Rozetka', 'Citrus', 'Епіцентр']) {
		await expect(page.getByText(partner, { exact: true }).first()).toBeVisible();
	}
});

test('availability filter narrows the list', async ({ page }) => {
	await page.goto('/items');
	await expect(page.getByRole('row').filter({ hasText: 'Wacom' })).toHaveCount(2);
	await page.getByRole('combobox').filter({ hasText: 'Всі статуси' }).selectOption({ label: 'Немає в наявності' });
	await expect(page.getByRole('row').filter({ hasText: 'Wacom Intuos M' })).toHaveCount(1);
	await expect(page.getByRole('row').filter({ hasText: 'XP-Pen' })).toHaveCount(0);
});

test('list filters survive a page reload', async ({ page }) => {
	await page.goto('/items');
	await page.getByRole('combobox').filter({ hasText: 'Всі статуси' }).selectOption({ label: 'Немає в наявності' });
	await expect(page.getByRole('row').filter({ hasText: 'XP-Pen' })).toHaveCount(0);
	await page.reload();
	await expect(page.getByRole('row').filter({ hasText: 'Wacom Intuos M' })).toHaveCount(1);
	await expect(page.getByRole('row').filter({ hasText: 'XP-Pen' })).toHaveCount(0);
});

test('price refresh progress is streamed with the token in a header, not the URL', async ({ page }) => {
	await page.goto('/items');
	const progress = page.waitForRequest('**/items/scrape-progress**');
	await page.getByRole('button', { name: 'Оновити всі ціни' }).click();

	const request = await progress;
	expect(new URL(request.url()).search).toMatch(/^\?run_id=[0-9a-f]{32}$/);
	expect(await request.headerValue('authorization')).toMatch(/^Bearer \S+/);
	await expect(page.getByRole('button', { name: 'Зупинити оновлення цін' })).toBeVisible();
	await page.getByRole('button', { name: 'Зупинити оновлення цін' }).click();
});
