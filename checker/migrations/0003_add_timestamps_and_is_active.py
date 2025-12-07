# Generated migration for adding timestamp and is_active fields

from django.db import migrations, models
from django.utils.timezone import now


class Migration(migrations.Migration):

    dependencies = [
        ('checker', '0002_alter_pricehistory_options'),
    ]

    operations = [
        # Add is_active to Partner
        migrations.AddField(
            model_name='partner',
            name='is_active',
            field=models.BooleanField(default=True, verbose_name='Активен'),
        ),
        # Add created_at to Partner
        migrations.AddField(
            model_name='partner',
            name='created_at',
            field=models.DateTimeField(auto_now_add=True, default=now, verbose_name='Дата создания'),
            preserve_default=False,
        ),
        # Add updated_at to Partner
        migrations.AddField(
            model_name='partner',
            name='updated_at',
            field=models.DateTimeField(auto_now=True, verbose_name='Дата обновления'),
        ),
        # Add created_at to PartnerItem
        migrations.AddField(
            model_name='partneritem',
            name='created_at',
            field=models.DateTimeField(auto_now_add=True, default=now, verbose_name='Дата создания'),
            preserve_default=False,
        ),
        # Add updated_at to PartnerItem
        migrations.AddField(
            model_name='partneritem',
            name='updated_at',
            field=models.DateTimeField(auto_now=True, verbose_name='Дата обновления'),
        ),
    ]
