import { api } from './client';

export interface CatalogField {
    key: string;
    label: string;
    required: boolean;
}

export interface ImportOutcome {
    source_id: number | null;
    source_name: string;
    total_rows: number;
    created: number;
    updated: number;
    unchanged: number;
    skipped: number;
    missing: number;
    sections: number;
    error: string | null;
    warnings: string[];
    items_skipped: { row: number; error: string }[];
}

export type SourceKind = 'google_sheet' | 'file';

export interface CatalogSourceDraft {
    kind: SourceKind;
    sheet_id: string;
    gid: string;
    sheet_name: string;
    brand: string | null;
    column_map: Record<string, string>;
    sections_as_category: boolean;
}

export interface CatalogSourceSave extends CatalogSourceDraft {
    name: string;
    is_active: boolean;
}

export interface CatalogSource extends CatalogSourceSave {
    id: number;
    file_name: string | null;
    last_import_at: string | null;
    last_result: ImportOutcome | null;
}

export interface Inspection {
    sheet_id: string;
    gid: string;
    rows: string[][];
    header_line: number | null;
    column_map: Record<string, string>;
    fields: CatalogField[];
    sheet_name: string;
    sheets: string[];
}

export interface PreviewRow {
    line: number;
    article: string;
    name: string;
    category: string | null;
    availability: string | null;
    rrp_price: string | null;
    wholesale_price: string | null;
    warranty: string | null;
    ean: string | null;
    brand: string | null;
}

export interface CatalogPreview {
    header_line: number;
    headers: string[];
    rows: PreviewRow[];
    outcome: ImportOutcome;
}

const MULTIPART = { headers: { 'Content-Type': 'multipart/form-data' } };

export const catalogApi = {
    fields: () => api.get<CatalogField[]>('/catalog/fields'),
    sources: () => api.get<CatalogSource[]>('/catalog/sources'),
    inspect: (url: string, gid = '') => api.post<Inspection>('/catalog/inspect', { url, gid }),
    preview: (draft: CatalogSourceDraft, sourceId?: number) =>
        api.post<CatalogPreview>('/catalog/preview', draft, { params: sourceId ? { source_id: sourceId } : {} }),
    create: (data: CatalogSourceSave) => api.post<CatalogSource>('/catalog/sources', data),
    update: (id: number, data: CatalogSourceSave) => api.put<CatalogSource>(`/catalog/sources/${id}`, data),
    remove: (id: number) => api.delete(`/catalog/sources/${id}`),
    importNow: (id: number) => api.post<ImportOutcome>(`/catalog/sources/${id}/import`),
    inspectFile: (file: File, sheetName = '') =>
        api.post<Inspection>('/catalog/inspect-file', uploadForm(file, { sheet_name: sheetName }), MULTIPART),
    previewFile: (file: File, draft: CatalogSourceDraft, sourceId?: number) =>
        api.post<CatalogPreview>('/catalog/preview-file', uploadForm(file, { draft: JSON.stringify(draft) }), {
            ...MULTIPART,
            params: sourceId ? { source_id: sourceId } : {},
        }),
    uploadFile: (id: number, file: File) =>
        api.post<ImportOutcome>(`/catalog/sources/${id}/upload`, uploadForm(file), MULTIPART),
};

export function uploadForm(file: Blob, fields: Record<string, string> = {}, name = (file as File).name): FormData {
    const form = new FormData();
    form.append('file', file, name);
    for (const [key, value] of Object.entries(fields)) form.append(key, value);
    return form;
}

export function sheetUrl(source: Pick<CatalogSource, 'sheet_id' | 'gid'>): string {
    const gid = source.gid ? `#gid=${source.gid}` : '';
    return `https://docs.google.com/spreadsheets/d/${source.sheet_id}/edit${gid}`;
}
