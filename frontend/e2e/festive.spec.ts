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

test('grandfather frost spills rrp violators as gifts that filter the report', async ({ page }) => {
	await loginAs(page, VIEWER);
	test.skip((await page.getByRole('button', { name: 'Вимкнути новорічну тему' }).count()) === 0, 'outside the New Year season');

	await page.goto('/dumping');
	const gifts = page.getByTestId('violator-gift');
	await expect(gifts).toHaveCount(2);
	const epicentr = gifts.filter({ hasText: 'Епіцентр' });
	await epicentr.click();
	await expect(epicentr).toHaveAttribute('aria-pressed', 'true');
	await expect(page.locator('tbody tr')).toHaveCount(1);
	await epicentr.click();
	await expect(page.locator('tbody tr')).toHaveCount(2);
});
