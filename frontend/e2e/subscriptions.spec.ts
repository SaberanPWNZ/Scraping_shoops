import { test, expect, loginAs, VIEWER } from './fixtures';

test.beforeEach(async ({ page }) => loginAs(page, VIEWER));

test('user follows an item and a partner and manages them in settings', async ({ page }) => {
	await page.goto('/items');
	await page.getByText('Wacom Intuos S').click();
	const itemSelect = page.getByRole('combobox', { name: 'Сповіщення в Telegram' });
	await itemSelect.selectOption({ label: 'Лише перетин РРЦ' });
	await page.reload();
	await expect(itemSelect).toHaveValue('rrp');

	await page.goto('/partners/rozetka');
	await page.getByRole('combobox', { name: 'Сповіщення в Telegram' }).selectOption({ label: 'Усі зміни' });

	await page.goto('/settings');
	await expect(page.getByText('Вкажіть Telegram ID у профілі')).toBeVisible();
	const list = page.getByTestId('subscriptions');
	await expect(list.getByRole('link')).toHaveText(['Rozetka', 'Wacom Intuos S']);
	await expect(list.getByRole('checkbox')).toHaveCount(2);
	await expect(list.getByRole('checkbox').nth(1)).toBeChecked();

	await page.getByRole('button', { name: 'Відписатися від Wacom Intuos S' }).click();
	await page.getByRole('button', { name: 'Відписатися від Rozetka' }).click();
	await expect(page.getByText('Підписок немає')).toBeVisible();
});
