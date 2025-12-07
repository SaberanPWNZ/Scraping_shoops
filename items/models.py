from django.db import models
from django.conf import settings
from checker.models import Partner


class Brand(models.Model):
    name = models.CharField(max_length=50, unique=True)


class Category(models.Model):
    """Item category model"""

    name = models.CharField(max_length=100)

    class Meta:
        verbose_name = "Категорія"
        verbose_name_plural = "Категорії"

    def __str__(self):
        return self.name


class Warranty(models.Model):
    """Item warranty model"""

    name = models.CharField(max_length=10)

    class Meta:
        verbose_name = "Гарантія"
        verbose_name_plural = "Гарантії"

    def __str__(self):
        return self.name


class Status(models.Model):
    """Item status model"""

    name = models.CharField(max_length=100)

    class Meta:
        verbose_name = "Статус"
        verbose_name_plural = "Статуси"

    def __str__(self):
        return self.name


class Item(models.Model):
    name = models.CharField(max_length=255, verbose_name="Назва товару")
    description = models.TextField(blank=True, verbose_name="Опис")
    original_url = models.URLField(verbose_name="Оригінальне посилання")
    image_url = models.URLField(blank=True, verbose_name="Посилання на зображення")
    category = models.CharField(max_length=100, blank=True, verbose_name="Категорія")
    brand = models.CharField(max_length=100, blank=True, verbose_name="Бренд")
    model = models.CharField(max_length=100, blank=True, verbose_name="Модель")
    article = models.CharField(max_length=100, blank=True, db_index=True, verbose_name="Артикул")
    rrp_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Рекомендована ціна")
    status = models.CharField(max_length=100, blank=True, verbose_name="Статус наявності")
    ean = models.CharField(max_length=50, blank=True, verbose_name="EAN код")
    warranty = models.CharField(max_length=50, blank=True, verbose_name="Гарантія")
    created_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товари"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class ItemPrice(models.Model):
    item = models.ForeignKey(
        Item, on_delete=models.CASCADE, related_name="prices", verbose_name="Товар"
    )
    partner = models.ForeignKey(
        Partner, on_delete=models.CASCADE, verbose_name="Партнер"
    )
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Ціна")
    currency = models.CharField(max_length=3, default="UAH", verbose_name="Валюта")
    is_available = models.BooleanField(default=True, verbose_name="В наявності")
    last_checked = models.DateTimeField(auto_now=True, verbose_name="Останнє оновлення")

    class Meta:
        verbose_name = "Ціна товару"
        verbose_name_plural = "Ціни товарів"
        unique_together = ("item", "partner")

    def __str__(self):
        return f"{self.item.name} - {self.partner.name}: {self.price} {self.currency}"


class ItemPartnerLink(models.Model):
    """
    Зв'язок между товаром (Item), партнером та посиланням на товар у партнера
    """
    item = models.ForeignKey(
        Item, 
        on_delete=models.CASCADE, 
        related_name='partner_links',
        verbose_name="Товар"
    )
    partner = models.ForeignKey(
        Partner, 
        on_delete=models.CASCADE, 
        related_name='item_links',
        verbose_name="Партнер"
    )
    partner_article = models.CharField(
        max_length=100, 
        blank=True,
        verbose_name="Артикул у партнера"
    )
    partner_url = models.URLField(
        verbose_name="Посилання на товар у партнера",
        help_text="Прямий лінк на товар на сайті партнера"
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name="Активна"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Створено"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Оновлено"
    )
    
    class Meta:
        verbose_name = "Посилання товару на партнера"
        verbose_name_plural = "Посилання товарів на партнерів"
        unique_together = ('item', 'partner', 'partner_article')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['item', 'partner']),
            models.Index(fields=['partner_article']),
        ]
    
    def __str__(self):
        return f"{self.item.name} → {self.partner.name}: {self.partner_article}"


class ScrapingTask(models.Model):
    STATUS_CHOICES = [
        ("pending", "Очікує"),
        ("running", "Виконується"),
        ("completed", "Завершено"),
        ("failed", "Помилка"),
    ]

    name = models.CharField(max_length=255, verbose_name="Назва задачі")
    url = models.URLField(verbose_name="URL для парсингу")
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="pending", verbose_name="Статус"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name="Створив"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    items_found = models.IntegerField(default=0, verbose_name="Знайдено товарів")
    error_message = models.TextField(
        blank=True, verbose_name="Повідомлення про помилку"
    )

    class Meta:
        verbose_name = "Задача скрейпінгу"
        verbose_name_plural = "Задачі скрейпінгу"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.status})"
