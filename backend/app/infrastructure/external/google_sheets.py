import csv
import io

import httpx

from app.core.config import settings


def build_csv_url(sheet_id: str, sheet_name: str = "", gid: str = "") -> str:
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"
    if gid:
        url += f"&gid={gid}"
    elif sheet_name:
        url += f"&sheet={sheet_name}"
    return url


async def fetch_sheet_table(sheet_id: str, gid: str = "", sheet_name: str = "") -> list[list[str]]:
    async with httpx.AsyncClient(
        timeout=settings.CATALOG_FETCH_TIMEOUT, follow_redirects=True
    ) as client:
        response = await client.get(build_csv_url(sheet_id, sheet_name, gid))
        response.raise_for_status()
    return list(csv.reader(io.StringIO(response.text)))
