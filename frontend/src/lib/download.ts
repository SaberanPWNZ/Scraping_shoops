// Chrome reads the blob after click() returns; revoking at once intermittently cancels the download.
export const REVOKE_DELAY_MS = 60_000;

export function downloadBlob(blob: Blob, filename: string): void {
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), REVOKE_DELAY_MS);
}

export function downloadCsv(csv: string, name: string): void {
    const date = new Date().toISOString().slice(0, 10);
    downloadBlob(new Blob(['﻿' + csv], { type: 'text/csv;charset=utf-8;' }), `${name}_${date}.csv`);
}
