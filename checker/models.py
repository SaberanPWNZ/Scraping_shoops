from django.db import models
from django.dispatch import receiver
from django.utils.text import slugify
from django.utils.timezone import now
from django.db.models.signals import pre_save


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
