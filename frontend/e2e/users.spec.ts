import { test, expect, login, loginAs, ADMIN, PASSWORD } from './fixtures';

test('new user registers, admin approves, user logs in', async ({ page, browser }) => {
	const email = `new-${Date.now()}@e2e.pricepulse.com.ua`;

	await page.goto('/register');
	await page.getByPlaceholder('Електронна пошта *').fill(email);
	await page.getByPlaceholder("Ім'я").fill('Новий');
	await page.getByPlaceholder('Пароль * (мін. 8 симв.)').fill(PASSWORD);
	await page.getByPlaceholder('Повторіть пароль *').fill(PASSWORD);
	await page.getByRole('button', { name: 'Зареєструватись' }).click();
	await expect(page.getByText('Реєстрація успішна')).toBeVisible();

	await login(page, email);
	await expect(page.getByText('Ваш акаунт очікує підтвердження адміністратора')).toBeVisible();

	const admin = await browser.newPage();
	await loginAs(admin, ADMIN);
	await admin.goto('/users');
	const card = admin.locator('div').filter({ hasText: email }).filter({ has: admin.getByRole('button', { name: 'Підтвердити' }) }).last();
	await card.getByRole('button', { name: 'Підтвердити' }).click();
	await expect(card.getByRole('button', { name: 'Підтвердити' })).toHaveCount(0);
	await admin.close();

	await login(page, email);
	await expect(page).toHaveURL('/');
});
