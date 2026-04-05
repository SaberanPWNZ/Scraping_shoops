from scrapling.fetchers import PlaywrightFetcher

from classes.store import BaseStore
from classes.status import Status
from classes.scraper_utils import clean_price


class ExeStore(BaseStore):
    def __init__(self, urls):
        super().__init__(shop_url='url')
        self.urls = urls

    def scrape_items(self):
        final_items_list = []
        for url in self.urls:
            try:
                page = PlaywrightFetcher().fetch(url)
                items = page.css('.product-list .product')
                for item in items:
                    try:
                        name_elem = item.css('h5').first
                        name = name_elem.text.strip().title() if name_elem else None

                        status_elem = item.css('.stock.yes').first
                        price_elem = item.css('.price.nowrap').first
                        price = price_elem.text.strip() if price_elem else None

                        article_elem = item.css('h5:nth-of-type(2)').first
                        article = None
                        if article_elem:
                            article_text = article_elem.text.strip()
                            article = article_text.split('Арт:')[-1].split('Код:')[0].strip()
                            if article == 'PTH460KOB':
                                article = article.replace('O', '0')

                        if name and price:
                            final_items_list.append({
                                'name': name,
                                'price': clean_price(price),
                                'article': article,
                                'status': Status.in_stock if status_elem else Status.not_in_stock,
                            })
                    except Exception as e:
                        print(f'Error processing item: {e}')
            except Exception as e:
                print(f'Error loading page: {e}')

        return final_items_list

    def compare_data_xp_pen(self, partner_list, article_dict, model, price_field='price'):
        missing_items = []

        for elem in partner_list:
            name = elem.get('name')
            price_partner = int(elem.get('price', 1)) if elem.get('price') is not None else 1
            article = article_dict.get(name)
            item = model.objects.filter(Q(article=article)).first()

            if item:
                item_price = int(getattr(item, price_field))

                if price_partner == item_price:
                    missing_items.append(f'✅ {article} - Ціна партнера: {price_partner} грн, РРЦ: {item_price} грн')
                elif price_partner < item_price:
                    missing_items.append(
                        f'🛑 {article} - Ціна нижча за РРЦ: {price_partner} грн, РРЦ: {item_price} грн'
                    )
                elif price_partner > item_price:
                    missing_items.append(
                        f'⚠️ {article} - Ціна вища за РРЦ: {price_partner} грн, РРЦ: {item_price} грн'
                    )
            else:
                missing_items.append(f'🔍 {name} не знайдено в базі данних')

        sorted_items = sorted(missing_items, key=lambda x: (not x.startswith('✅'), x))
        return sorted_items
