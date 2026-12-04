import { readFile } from 'node:fs/promises';
import { test, expect, loginAs, VIEWER } from './fixtures';

test.beforeEach(async ({ page }) => loginAs(page, VIEWER));

test('dumping page lists prices below RRP and exports CSV', async ({ page }) => {
	await page.goto('/dumping');
	const rows = page.getByRole('row').filter({ hasText: 'CTL-S' });
	await expect(rows).toHaveCount(2);
	await expect(rows.filter({ hasText: 'Епіцентр' })).toContainText('⛔ нижче партнерської ціни');
	await expect(rows.filter({ hasText: 'Rozetka' })).not.toContainText('⛔');

	const download = page.waitForEvent('download');
	await page.getByRole('button', { name: 'Завантажити CSV' }).click();
	const csv = await readFile(await (await download).path(), 'utf8');
	expect(csv).toContain('CTL-S');
	expect(csv).toContain('Епіцентр');
});

test('partner report with a cyrillic slug shows summary and downloads XLSX', async ({ page }) => {
	await page.goto('/partners');
	await page.getByText('Епіцентр').first().click();
	await expect(page.getByRole('heading', { name: 'Епіцентр' })).toBeVisible();
	await expect(page.getByRole('img', { name: 'Епіцентр' })).toHaveAttribute('src', /epicentrk\.ua/);

	const summary = page.getByTestId('report-summary');
	await expect(summary).toContainText('Нижче РРЦ');
	await expect(page.getByTestId('report-dumping').locator('tbody tr')).toHaveCount(1);
	const violations = page.getByTestId('report-violations').locator('tbody tr');
	await expect(violations).toHaveCount(1);
	await expect(violations.first()).toContainText('триває');
	const evidenceDownload = page.waitForEvent('download');
	await violations.first().getByRole('button', { name: 'HTML' }).click();
	const evidence = await evidenceDownload;
	expect(evidence.suggestedFilename()).toBe('епіцентр-CTL-S-1.html');
	expect(await readFile(await evidence.path(), 'utf8')).toContain('4 100 ₴');

	const download = page.waitForEvent('download');
	await page.getByRole('button', { name: 'XLSX' }).click();
	const file = await download;
	expect(file.suggestedFilename()).toMatch(/\.xlsx$/);
	const bytes = await readFile(await file.path());
	expect(bytes.subarray(0, 2).toString()).toBe('PK');
});
