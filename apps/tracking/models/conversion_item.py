"""Pozycje produktowe konwersji."""

from django.db import models

from .conversion import Conversion


class ConversionItem(models.Model):
    """Pozycja produktowa powiązana z konwersją."""

    conversion = models.ForeignKey(Conversion, on_delete=models.CASCADE, related_name="items")
    position = models.PositiveSmallIntegerField()
    product_id = models.CharField(max_length=128, blank=True)
    variant_id = models.CharField(max_length=128, blank=True)
    name = models.CharField(max_length=300, blank=True)
    variant = models.CharField(max_length=300, blank=True)
    price = models.DecimalField(max_digits=18, decimal_places=4)
    quantity = models.DecimalField(max_digits=18, decimal_places=4)
    url = models.TextField(blank=True)

    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["conversion", "position"], name="zt_unique_item_position")]

    def __str__(self):
        """Zwraca krótki opis rekordu."""
        return f"{self.name or self.product_id} x {self.quantity}"
