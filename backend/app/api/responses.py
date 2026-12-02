from datetime import datetime

from fastapi.responses import Response, StreamingResponse


def csv_download(content: str, name: str) -> StreamingResponse:
    filename = f"{name}_{datetime.now().strftime('%Y-%m-%d')}.csv"
    return StreamingResponse(
        iter([content]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def file_download(content: bytes, filename: str) -> Response:
    return Response(
        content,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
