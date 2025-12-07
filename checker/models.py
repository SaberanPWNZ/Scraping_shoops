from django.db import models
from django.dispatch import receiver
from django.utils.text import slugify
from django.utils.timezone import now
from django.db.models.signals import pre_save


class Partner(models.Model):
    name = models.CharField(
        max_length=100, unique=True, null=False, verbose_name="Название"
    )
    web_site = models.URLField(
        max_length=200, null=True, blank=True, verbose_name="Веб-сайт"
    )
    logo = models.ImageField(
        upload_to="partner_logos/", null=True, blank=True, verbose_name="Логотип"
    )
    slug = models.SlugField(
        max_length=255, unique=True, blank=True, verbose_name="URL слаг"
    )
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = "Партнер"
        verbose_name_plural = "Партнеры"
        ordering = ["name"]

    def __str__(self):
        return self.name


class PartnerItem(models.Model):
    partner = models.ForeignKey(
        Partner,
        on_delete=models.CASCADE,
        related_name="partner_items",
        verbose_name="Партнер",
    )
    article = models.CharField(
        max_length=50, blank=False, db_index=True, verbose_name="Артикул"
    )
    price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, db_index=True, verbose_name="Цена"
    )
    status = models.CharField(max_length=50, blank=True, verbose_name="Статус")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")
    availability = models.CharField(max_length=50)
    last_updated = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        verbose_name = "Товар партнера"
        verbose_name_plural = "Товары партнеров"

    def __str__(self):
        return f"{self.partner.name} - {self.article}"


class PriceHistory(models.Model):
    partner_item = models.ForeignKey(
        PartnerItem, on_delete=models.CASCADE, related_name="price_history"
    )
    price = models.DecimalField(max_digits=10, decimal_places=2)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Історія цін"
        verbose_name_plural = "Історії цін"


class ProductURL(models.Model):
    """User-provided URLs for scraping"""
    PARTNER_CHOICES = [
        ('rozetka', 'Rozetka'),
        ('comfy', 'Comfy'),
        ('moyo', 'MOYO'),
        ('fotos', 'Fotos'),
        ('f', 'F'),
        ('mta', 'MTA'),
        ('auchan', 'Auchan'),
        ('citrus', 'Citrus'),
        ('brain', 'Brain'),
        ('click', 'Click'),
        ('comtrading', 'ComTrading'),
        ('exe', 'EXE'),
        ('itbox', 'Itbox'),
        ('ktc', 'KTC'),
        ('portativ', 'Portativ'),
        ('setevuha', 'Setevuha'),
        ('telemart', 'Telemart'),
        ('wacomstore', 'WacomStore'),
        ('wo', 'WO'),
        ('can', 'CAN'),
        ('unknown', 'Unknown'),
    ]
    
    url = models.URLField(max_length=500, verbose_name="URL")
    partner = models.CharField(
        max_length=50, 
        choices=PARTNER_CHOICES, 
        default='unknown',
        verbose_name="Партнер"
    )
    user = models.ForeignKey(
        'users.User',
        on_delete=models.CASCADE,
        related_name='product_urls',
        verbose_name="Користувач",
        null=True,
        blank=True
    )
    is_processed = models.BooleanField(default=False, verbose_name="Оброблено")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата створення")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата оновлення")

    class Meta:
        verbose_name = "URL Продукту"
        verbose_name_plural = "URL Продуктів"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.partner} - {self.url[:50]}"


class ProductData(models.Model):
    """Scraped product data from partner URLs"""
    product_url = models.OneToOneField(
        ProductURL,
        on_delete=models.CASCADE,
        related_name='scraped_data',
        verbose_name="URL Продукту"
    )
    title = models.CharField(max_length=255, verbose_name="Назва")
    description = models.TextField(blank=True, verbose_name="Опис")
    price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Ціна"
    )
    rrp_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="РРЦ"
    )
    article = models.CharField(
        max_length=100, blank=True, db_index=True, verbose_name="Артикул"
    )
    ean = models.CharField(
        max_length=50, blank=True, verbose_name="EAN"
    )
    warranty = models.CharField(
        max_length=100, blank=True, verbose_name="Гарантія"
    )
    image_url = models.URLField(
        max_length=500, blank=True, verbose_name="URL Зображення"
    )
    availability = models.CharField(
        max_length=50, blank=True, verbose_name="Доступність"
    )
    raw_data = models.JSONField(
        default=dict, blank=True, verbose_name="Сирі дані"
    )
    scraped_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата скреплення")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата оновлення")

    class Meta:
        verbose_name = "Дані Продукту"
        verbose_name_plural = "Дані Продуктів"

    def __str__(self):
        return self.title


class UserProductCatalog(models.Model):
    """User's internal product catalog"""
    user = models.ForeignKey(
        'users.User',
        on_delete=models.CASCADE,
        related_name='product_catalogs',
        verbose_name="Користувач"
    )
    name = models.CharField(max_length=255, verbose_name="Назва каталогу")
    description = models.TextField(blank=True, verbose_name="Опис")
    is_active = models.BooleanField(default=True, verbose_name="Активний")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата створення")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата оновлення")

    class Meta:
        verbose_name = "Каталог користувача"
        verbose_name_plural = "Каталоги користувача"

    def __str__(self):
        return f"{self.user.username} - {self.name}"


class URLMatch(models.Model):
    """Matches between ProductURL and internal catalog items"""
    CONFIDENCE_LEVELS = [
        ('high', 'Висока (>90%)'),
        ('medium', 'Середня (70-90%)'),
        ('low', 'Низька (<70%)'),
        ('manual', 'Ручна'),
    ]
    
    product_data = models.ForeignKey(
        ProductData,
        on_delete=models.CASCADE,
        related_name='matches',
        verbose_name="Дані Продукту"
    )
    item_id = models.IntegerField(verbose_name="ID Товару")
    item_name = models.CharField(max_length=255, blank=True, verbose_name="Назва товару")
    confidence_level = models.CharField(
        max_length=10,
        choices=CONFIDENCE_LEVELS,
        default='low',
        verbose_name="Рівень впевненості"
    )
    confidence_score = models.FloatField(
        default=0.0, verbose_name="Оцінка впевненості"
    )
    match_reasons = models.JSONField(
        default=list, blank=True, verbose_name="Причини збігу"
    )
    is_confirmed = models.BooleanField(default=False, verbose_name="Підтверджено")
    confirmed_by = models.ForeignKey(
        'users.User',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='confirmed_matches',
        verbose_name="Підтверджено користувачем"
    )
    confirmed_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Дата підтвердження"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата створення")

    class Meta:
        verbose_name = "Збіг URL"
        verbose_name_plural = "Збіги URL"
        ordering = ['-confidence_score']

    def __str__(self):
        return f"{self.product_data.title} → {self.item_name}"


class TaskLog(models.Model):
    """Logs for background tasks"""
    TASK_TYPES = [
        ('scrape', 'Скреплення'),
        ('match', 'Зіставлення'),
        ('sync', 'Синхронізація'),
        ('update', 'Оновлення'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Очікування'),
        ('processing', 'Обробка'),
        ('completed', 'Завершено'),
        ('failed', 'Помилка'),
    ]
    
    product_url = models.ForeignKey(
        ProductURL,
        on_delete=models.CASCADE,
        related_name='task_logs',
        verbose_name="URL Продукту"
    )
    task_type = models.CharField(
        max_length=20, choices=TASK_TYPES, verbose_name="Тип завдання"
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="Статус"
    )
    celery_task_id = models.CharField(
        max_length=100, blank=True, verbose_name="ID завдання Celery"
    )
    error_message = models.TextField(blank=True, verbose_name="Повідомлення про помилку")
    result = models.JSONField(
        default=dict, blank=True, verbose_name="Результат"
    )
    started_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Час початку"
    )
    completed_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Час завершення"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата створення")

    class Meta:
        verbose_name = "Журнал завдання"
        verbose_name_plural = "Журнали завдань"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_task_type_display()} - {self.product_url}"


class SyncSchedule(models.Model):
    """Schedules for syncing user catalogs"""
    FREQUENCY_CHOICES = [
        ('hourly', 'Щогодини'),
        ('daily', 'Щодня'),
        ('weekly', 'Щотижня'),
        ('monthly', 'Щомісяця'),
        ('manual', 'Ручно'),
    ]
    
    user = models.ForeignKey(
        'users.User',
        on_delete=models.CASCADE,
        related_name='sync_schedules',
        verbose_name="Користувач"
    )
    catalog = models.ForeignKey(
        UserProductCatalog,
        on_delete=models.CASCADE,
        related_name='sync_schedules',
        verbose_name="Каталог"
    )
    frequency = models.CharField(
        max_length=20, choices=FREQUENCY_CHOICES, default='daily', verbose_name="Частота"
    )
    is_active = models.BooleanField(default=True, verbose_name="Активна")
    last_synced = models.DateTimeField(
        null=True, blank=True, verbose_name="Останній синхронізований"
    )
    next_sync = models.DateTimeField(
        null=True, blank=True, verbose_name="Наступна синхронізація"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата створення")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата оновлення")

    class Meta:
        verbose_name = "Розклад синхронізації"
        verbose_name_plural = "Розклади синхронізації"
        unique_together = ('user', 'catalog')

    def __str__(self):
        return f"{self.user.username} - {self.catalog.name} ({self.get_frequency_display()})"
