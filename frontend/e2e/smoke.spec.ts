import { test, expect, loginAs, ADMIN } from './fixtures';

const PAGES: [string, string][] = [
	['/', 'ТОВАРІВ'],
	['/items', 'Товари'],
	['/catalog', '+ Додати джерело'],
	['/partners', 'Партнери'],
	['/dumping', 'Демпінг'],
	['/link-health', 'Стан парсингу'],
	['/tasks', 'Завдання'],
	['/settings', 'Налаштування'],
	['/users', 'Користувачі'],
	['/admin/audit-logs', 'Журнал дій'],
	['/admin/ip-blocks', 'Заблоковані IP']
];

test.beforeEach(async ({ page }) => loginAs(page, ADMIN));

test('every page renders without script errors', async ({ page }) => {
	for (const [path, text] of PAGES) {
		await page.goto(path);
		await expect(page.getByText(text, { exact: false }).first(), path).toBeVisible();
	}
});

test('item selection drives the bulk action bar', async ({ page }) => {
	await page.goto('/items');
	const boxes = page.getByRole('row').filter({ hasText: 'Wacom' }).getByRole('checkbox');
	await boxes.first().check();
	await expect(page.getByText('Обрано: 1')).toBeVisible();
	await boxes.nth(1).check();
	await expect(page.getByText('Обрано: 2')).toBeVisible();
	await boxes.first().uncheck();
	await expect(page.getByText('Обрано: 1')).toBeVisible();
	await page.getByRole('button', { name: 'Зняти вибір' }).click();
	await expect(page.getByText(/Обрано:/)).toHaveCount(0);
	await expect(boxes.nth(1)).not.toBeChecked();
});

test('partner edit form opens with current values and cancels', async ({ page }) => {
	await page.goto('/partners/rozetka');
	await page.getByRole('button', { name: 'Редагувати' }).click();
	await expect(page.getByPlaceholder('Назва партнера')).toHaveValue('Rozetka');
	await expect(page.getByPlaceholder('https://example.com', { exact: true })).toHaveValue('https://rozetka.com.ua');
	await page.getByRole('button', { name: 'Скасувати' }).first().click();
	await expect(page.getByPlaceholder('Назва партнера')).toHaveCount(0);
});

test('catalog source editor and link form react to input', async ({ page }) => {
	await page.goto('/catalog');
	await page.getByRole('button', { name: '+ Додати джерело' }).click();
	await expect(page.getByRole('button', { name: /Скасувати/ }).first()).toBeVisible();

	await page.goto('/items/1');
	await page.getByPlaceholder('URL товару на сайті партнера *').fill('https://rozetka.com.ua/p/new/');
	await expect(page.getByText('Rozetka').first()).toBeVisible();
});

test('mobile menu opens and closes on navigation', async ({ page }) => {
	await page.setViewportSize({ width: 390, height: 800 });
	await page.goto('/items');
	await page.getByRole('button', { name: 'Меню' }).click();
	const mobileLink = page.getByRole('link', { name: 'Демпінг' }).last();
	await expect(mobileLink).toBeVisible();
	await mobileLink.click();
	await expect(page).toHaveURL('/dumping');
	await expect(page.getByRole('link', { name: 'Демпінг' }).last()).toBeHidden();
});

test('price chart redraws when the period changes', async ({ page }) => {
	await page.goto('/items/1');
	const canvas = page.locator('canvas').first();
	await expect(canvas).toBeVisible();
	const before = await canvas.screenshot();
	await page.getByRole('button', { name: '30д', exact: true }).click();
	await expect.poll(async () => Buffer.compare(before, await canvas.screenshot())).not.toBe(0);
});
