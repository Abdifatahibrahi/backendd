from rest_framework import serializers
from .models import Category, Supplier, Product, StockHistory


class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.SerializerMethodField()
    active_products_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = "__all__"
        read_only_fields = ("created_at", "updated_at")

    def get_product_count(self, obj):
        return obj.products.count()

    def get_active_products_count(self, obj):
        return obj.products.filter(is_active=True).count()


class SupplierSerializer(serializers.ModelSerializer):
    product_count = serializers.SerializerMethodField()
    active_products_count = serializers.SerializerMethodField()

    class Meta:
        model = Supplier
        fields = "__all__"
        read_only_fields = ("created_at", "updated_at")

    def get_product_count(self, obj):
        return obj.products.count()

    def get_active_products_count(self, obj):
        return obj.products.filter(is_active=True).count()


class ProductListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    is_out_of_stock = serializers.BooleanField(read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)
    profit_margin = serializers.FloatField(read_only=True)
    stock_value = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )

    class Meta:
        model = Product
        fields = (
            "id",
            "name",
            "sku",
            "category",
            "category_name",
            "supplier",
            "supplier_name",
            "price",
            "cost",
            "stock_quantity",
            "min_stock_level",
            "is_out_of_stock",
            "is_low_stock",
            "profit_margin",
            "stock_value",
            "image",
            "is_active",
            "created_at",
        )


class ProductDetailSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    is_out_of_stock = serializers.BooleanField(read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)
    profit_margin = serializers.FloatField(read_only=True)
    stock_value = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )

    class Meta:
        model = Product
        fields = "__all__"


class StockHistorySerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    created_by_name = serializers.CharField(
        source="created_by.username", read_only=True
    )

    class Meta:
        model = StockHistory
        fields = "__all__"
        read_only_fields = ("created_at",)


class StockUpdateSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=StockHistory.ACTION_CHOICES)
    quantity = serializers.IntegerField(min_value=1)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        product = self.context["product"]
        action = attrs["action"]
        quantity = attrs["quantity"]

        if action == "out" and quantity > product.stock_quantity:
            raise serializers.ValidationError(
                f"Insufficient stock. Available: {product.stock_quantity}"
            )

        return attrs
