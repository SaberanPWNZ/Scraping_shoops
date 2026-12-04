import type { Page } from '@playwright/test';
import { test, expect, login, loginAs, VIEWER } from './fixtures';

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
	await expect(gifts.first()).toContainText('1 товар');
	const epicentr = gifts.filter({ hasText: 'Епіцентр' });
	await epicentr.click();
	await expect(epicentr).toHaveAttribute('aria-pressed', 'true');
	await expect(page.locator('tbody tr')).toHaveCount(1);
	await epicentr.click();
	await expect(page.locator('tbody tr')).toHaveCount(2);
});

test('partner page spills breached items as gifts or shows a happy grandfather frost', async ({ page }) => {
	await loginAs(page, VIEWER);
	test.skip((await page.getByRole('button', { name: 'Вимкнути новорічну тему' }).count()) === 0, 'outside the New Year season');

	await page.goto('/partners/rozetka');
	const gift = page.getByTestId('violator-gift');
	await expect(gift).toHaveCount(1);
	await expect(gift).toContainText('Wacom Intuos S');
	await expect(gift).toHaveAttribute('href', /\/items\/\d+$/);

	await page.goto('/partners/citrus');
	await expect(page.getByTestId('happy-frost')).toBeVisible();
	await expect(page.getByTestId('violator-sack')).toHaveCount(0);
});

test('new year theme can be switched from the mobile menu', async ({ page }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await loginAs(page, VIEWER);
	await page.getByRole('button', { name: 'Меню' }).click();
	const toggle = page.getByRole('switch', { name: /Новорічна тема/ });
	test.skip((await toggle.count()) === 0, 'outside the New Year season');

	await expect(toggle).toHaveAttribute('aria-checked', 'true');
	await toggle.click();
	await expect(toggle).toHaveAttribute('aria-checked', 'false');
	await page.reload();
	await page.getByRole('button', { name: 'Меню' }).click();
	await expect(page.getByRole('switch', { name: /Новорічна тема/ })).toHaveAttribute('aria-checked', 'false');
});

test('the login page turns into a winter night with a moon behind the form', async ({ page }) => {
	await page.goto('/login');
	const night = page.getByTestId('login-night');
	test.skip((await night.count()) === 0, 'outside the New Year season');

	await expect(night).toBeVisible();
	await page.evaluate(() => localStorage.setItem('festiveHidden', '1'));
	await page.reload();
	await expect(page.getByRole('button', { name: 'Увійти' })).toBeVisible();
	await expect(night).toHaveCount(0);
});

test('bell sound is off by default and is switched on in settings', async ({ page }) => {
	await loginAs(page, VIEWER);
	test.skip((await page.getByRole('button', { name: 'Вимкнути новорічну тему' }).count()) === 0, 'outside the New Year season');
	await page.goto('/settings');
	const card = page.getByTestId('festive-settings');

	const decorations = card.getByRole('switch', { name: /Прикраси/ });
	const sound = card.getByRole('switch', { name: /Звук/ });
	await expect(sound).toHaveAttribute('aria-checked', 'false');
	await sound.click();
	await expect(sound).toHaveAttribute('aria-checked', 'true');
	await page.reload();
	await expect(sound).toHaveAttribute('aria-checked', 'true');

	await decorations.click();
	await expect(sound).toBeDisabled();
	await expect(page.getByTestId('festive-tree')).toHaveCount(0);
});

test.describe('with animations', () => {
	test.use({ reducedMotion: 'no-preference' });

	async function loginAndWaitForGreeting(page: Page) {
		await login(page, VIEWER);
		await page.waitForFunction(
			() => document.querySelector('[data-testid="festive-welcome"]') || location.pathname === '/'
		);
		return page.getByTestId('festive-welcome');
	}

	async function countBells(page: Page) {
		await page.addInitScript(() => {
			const w = window as unknown as { bells: number };
			w.bells = 0;
			const create = AudioContext.prototype.createOscillator;
			AudioContext.prototype.createOscillator = function () {
				w.bells += 1;
				return create.call(this);
			};
		});
		return () => page.evaluate(() => (window as unknown as { bells: number }).bells);
	}

	test('grandfather frost opens his sack to greet the user after login', async ({ page }) => {
		const welcome = await loginAndWaitForGreeting(page);
		test.skip((await welcome.count()) === 0, 'outside the New Year season');

		await expect(welcome).toBeVisible();
		await expect(welcome).toContainText('З поверненням!');
		await expect(page).toHaveURL('/', { timeout: 5000 });
		await expect(welcome).toHaveCount(0);
	});

	test('the greeting can be skipped with a click', async ({ page }) => {
		const welcome = await loginAndWaitForGreeting(page);
		test.skip((await welcome.count()) === 0, 'outside the New Year season');

		await welcome.click();
		await expect(page).toHaveURL('/', { timeout: 1500 });
	});

	test('the sack rings bells only when the sound is switched on', async ({ page }) => {
		const bells = await countBells(page);
		await page.goto('/login');
		test.skip((await page.getByTestId('login-night').count()) === 0, 'outside the New Year season');

		await page.evaluate(() => localStorage.setItem('festiveSound', '1'));
		const welcome = await loginAndWaitForGreeting(page);
		await expect(welcome).toBeVisible();
		await expect.poll(bells).toBeGreaterThan(0);
	});

	test('the sack stays silent by default', async ({ page }) => {
		const bells = await countBells(page);
		const welcome = await loginAndWaitForGreeting(page);
		test.skip((await welcome.count()) === 0, 'outside the New Year season');

		await expect(page).toHaveURL('/', { timeout: 5000 });
		expect(await bells()).toBe(0);
	});
});
