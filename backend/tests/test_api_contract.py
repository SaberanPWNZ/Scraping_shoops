from types import SimpleNamespace

from fastapi.routing import APIRoute, iter_route_contexts

from app.main import app
from app.schemas.catalog import CatalogSourceOut
from app.schemas.item import ItemListOut
from app.schemas.partner import PartnerDetailOut

NON_JSON_ROUTES = {
    "metrics",
    "root",
    "health_check",
    "dumping_csv",
    "scrape_progress_sse",
    "download_scrape_sample",
    "download_price_evidence",
    "export_partner_csv",
    "export_partner_report",
}


def testEveryJsonRouteDeclaresItsResponseModel():
    routes = [context.original_route for context in iter_route_contexts(app.routes)]
    untyped = {
        route.name
        for route in routes
        if isinstance(route, APIRoute) and route.response_model is None and route.status_code != 204
    }
    assert untyped == NON_JSON_ROUTES


def testResponseSchemasMarkDefaultedFieldsRequired():
    schema = ItemListOut.model_json_schema(mode="serialization")
    assert {"partner_link_count", "any_available", "brand"} <= set(schema["required"])
    assert ItemListOut.model_json_schema(mode="validation")["required"] == ["id", "name"]


def testPartnerDetailCarriesLogo():
    partner = SimpleNamespace(
        id=1,
        name="Rozetka",
        slug="rozetka",
        web_site="https://rozetka.com.ua",
        is_active=True,
        logo=None,
    )
    detail = PartnerDetailOut.from_orm_with_logo(partner, items=[])
    assert detail.logo_url == "https://www.google.com/s2/favicons?domain=rozetka.com.ua&sz=64"
    assert detail.items == []


def testStoredImportResultFromOlderVersionStillValidates():
    source = SimpleNamespace(
        id=1,
        name="WACOM",
        kind="google_sheet",
        sheet_id="s",
        gid="0",
        sheet_name="WACOM",
        file_name=None,
        brand=None,
        column_map={},
        sections_as_category=True,
        is_active=True,
        last_import_at=None,
        last_result={
            "source_id": 1,
            "source_name": "WACOM",
            "created": 2,
            "items_created": [{"article": "A", "name": "B"}],
            "items_skipped": [{"row": 4, "error": "no article"}],
        },
    )
    out = CatalogSourceOut.model_validate(source).model_dump()
    assert out["last_result"]["created"] == 2
    assert out["last_result"]["missing"] == 0
    assert out["last_result"]["items_skipped"] == [{"row": 4, "error": "no article"}]
    assert "items_created" not in out["last_result"]
