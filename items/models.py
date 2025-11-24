from django.db import models
from django.conf import settings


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


class Partner(models.Model):
    name = models.CharField(max_length=255, verbose_name="Назва партнера")
    website = models.URLField(verbose_name="Веб-сайт")
    is_active = models.BooleanField(default=True, verbose_name="Активний")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Партнер"
        verbose_name_plural = "Партнери"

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
    created_at = models.DateTimeField(auto_now_add=True)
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
