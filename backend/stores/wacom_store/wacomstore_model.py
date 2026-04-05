from classes.status import Status
from classes.store import BaseStore
from stores.wacom_store.wacom_store_info import headers


class WacomStore(BaseStore):
    def __init__(self):
        super().__init__(shop_url='https://wacomstore.com.ua/', headers=headers)
        self.items = []

    def generate_info_with_many_links(self, links: list, products_link_locator: str, name_elem_locator: str,
                                      price_elem_locator: str, article_elem_locator: str):
        return super().generate_info_with_many_links(
            links=links, products_link_locator=products_link_locator, name_elem_locator=name_elem_locator,
            price_elem_locator=price_elem_locator, article_elem_locator=article_elem_locator)
