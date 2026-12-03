import { test, expect, login, loginAs, ADMIN, PENDING } from './fixtures';

test('anonymous visitor is sent to the login page', async ({ page }) => {
	await page.goto('/items');
	await expect(page).toHaveURL('/login');
});

test('wrong password keeps the user on the login page', async ({ page }) => {
	await login(page, `nobody-${Date.now()}@e2e.pricepulse.com.ua`, 'Wrong-pass1');
	await expect(page.getByText('Incorrect email or password')).toBeVisible();
	await expect(page).toHaveURL('/login');
});

test('unapproved user is told to wait for approval', async ({ page }) => {
	await login(page, PENDING);
	await expect(page.getByText('Ваш акаунт очікує підтвердження адміністратора')).toBeVisible();
});

test('admin logs in, sees the dashboard and logs out', async ({ page }) => {
	await loginAs(page, ADMIN);
	await expect(page.getByText('ТОВАРІВ', { exact: false }).first()).toBeVisible();
	await page.getByRole('button', { name: 'Вийти' }).first().click();
	await expect(page).toHaveURL('/login');
	await page.goto('/items');
	await expect(page).toHaveURL('/login');
});

test('an expired access token is renewed without sending the user to login', async ({ page }) => {
	await loginAs(page, ADMIN);
	await page.evaluate(() => localStorage.setItem('token', 'expired'));

	await page.goto('/items');
	await expect(page.getByText('Wacom Intuos S')).toBeVisible();
	await expect(page).toHaveURL('/items');
	expect(await page.evaluate(() => localStorage.getItem('token'))).not.toBe('expired');
});

test('a rejected refresh token ends the session', async ({ page }) => {
	await loginAs(page, ADMIN);
	await page.evaluate(() => {
		localStorage.setItem('token', 'expired');
		localStorage.setItem('refresh_token', 'revoked');
	});

	await page.goto('/items');
	await expect(page).toHaveURL('/login');
	expect(await page.evaluate(() => localStorage.getItem('refresh_token'))).toBeNull();
});
