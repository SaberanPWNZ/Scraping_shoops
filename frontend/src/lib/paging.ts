export interface OffsetPage {
    skip: number;
    limit: number;
    total: number;
}

export function hasPrev(page: OffsetPage): boolean {
    return page.skip > 0;
}

export function hasNext(page: OffsetPage): boolean {
    return page.skip + page.limit < page.total;
}

export function prevSkip(page: OffsetPage): number {
    return Math.max(0, page.skip - page.limit);
}

export function nextSkip(page: OffsetPage): number {
    return hasNext(page) ? page.skip + page.limit : page.skip;
}
