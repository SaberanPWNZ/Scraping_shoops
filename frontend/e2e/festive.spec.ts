import { test, expect, loginAs, VIEWER } from './fixtures';

test('new year decorations can be switched off and stay off', async ({ page }) => {
	await loginAs(page, VIEWER);
	const off = page.getByRole('button', { name: 'Вимкнути новорічну тему' });
	test.skip((await off.count()) === 0, 'outside the New Year season');

	await expect(page.getByTestId('festive-tree')).toBeVisible();
	await off.click();
	await expect(page.getByTestId('festive-tree')).toHaveCount(0);
	await page.reload();
	await expect(page.getByRole('button', { name: 'Увімкнути новорічну тему' })).toBeVisible();
	await expect(page.getByTestId('festive-frost')).toHaveCount(0);
	await page.getByRole('button', { name: 'Увімкнути новорічну тему' }).click();
	await expect(page.getByTestId('festive-frost')).toBeVisible();
});
