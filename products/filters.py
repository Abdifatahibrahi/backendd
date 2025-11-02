import django_filters
from .models import Product


class ProductFilter(django_filters.FilterSet):
    name = django_filters.CharFilter(lookup_expr="icontains")
    sku = django_filters.CharFilter(lookup_expr="exact")
    category = django_filters.CharFilter(
        field_name="category__name", lookup_expr="icontains"
    )
    supplier = django_filters.CharFilter(
        field_name="supplier__name", lookup_expr="icontains"
    )
    min_price = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
    min_stock = django_filters.NumberFilter(
        field_name="stock_quantity", lookup_expr="gte"
    )
    max_stock = django_filters.NumberFilter(
        field_name="stock_quantity", lookup_expr="lte"
    )

    class Meta:
        model = Product
        fields = ["category", "supplier", "is_active"]
