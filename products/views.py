from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters
from django.db.models import Count, Sum, Q, F, Avg
from django.db import transaction
from .models import Category, Supplier, Product, StockHistory
from .serializers import *
from .filters import ProductFilter
from .permissions import IsAdminOrReadOnly


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]

    def perform_destroy(self, instance):
        """Prevent deletion if category has products"""
        if instance.products.exists():
            raise serializers.ValidationError(
                "Cannot delete category with associated products. "
                "Please reassign or delete the products first."
            )
        instance.delete()


class SupplierViewSet(viewsets.ModelViewSet):
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "contact_person", "email", "phone"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]

    def perform_destroy(self, instance):
        """Prevent deletion if supplier has products"""
        if instance.products.exists():
            raise serializers.ValidationError(
                "Cannot delete supplier with associated products. "
                "Please reassign or delete the products first."
            )
        instance.delete()


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.select_related("category", "supplier")
    # permission_classes = [IsAuthenticated]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_class = ProductFilter
    search_fields = ["name", "sku", "description", "barcode"]
    ordering_fields = ["name", "price", "stock_quantity", "created_at", "updated_at"]
    ordering = ["-created_at"]

    def get_serializer_class(self):
        if self.action == "list":
            return ProductListSerializer
        elif self.action in ["retrieve", "create", "update", "partial_update"]:
            return ProductDetailSerializer
        return ProductDetailSerializer

    def get_queryset(self):
        queryset = super().get_queryset()

        # Filter by stock status
        out_of_stock = self.request.query_params.get("out_of_stock")
        if out_of_stock == "true":
            queryset = queryset.filter(stock_quantity=0)
        elif out_of_stock == "false":
            queryset = queryset.filter(stock_quantity__gt=0)

        low_stock = self.request.query_params.get("low_stock")
        if low_stock == "true":
            queryset = queryset.filter(stock_quantity__lte=F("min_stock_level"))

        return queryset

    @action(detail=True, methods=["post"])
    def update_stock(self, request, pk=None):
        """Update product stock with history tracking"""
        product = self.get_object()
        serializer = StockUpdateSerializer(
            data=request.data, context={"product": product}
        )

        if serializer.is_valid():
            with transaction.atomic():
                action = serializer.validated_data["action"]
                quantity = serializer.validated_data["quantity"]
                notes = serializer.validated_data.get("notes", "")
                previous_quantity = product.stock_quantity

                # Calculate new quantity based on action
                if action == "in":
                    new_quantity = previous_quantity + quantity
                elif action == "out":
                    new_quantity = previous_quantity - quantity
                else:  # adjustment
                    new_quantity = quantity

                # Update product stock
                product.stock_quantity = new_quantity
                product.save()

                # Create stock history record
                StockHistory.objects.create(
                    product=product,
                    action=action,
                    quantity=quantity,
                    previous_quantity=previous_quantity,
                    new_quantity=new_quantity,
                    notes=notes,
                    created_by=request.user,
                )

            return Response(
                {
                    "message": f"Stock updated successfully",
                    "previous_quantity": previous_quantity,
                    "new_quantity": new_quantity,
                    "action": action,
                }
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["get"])
    def stock_history(self, request, pk=None):
        """Get stock history for a product"""
        product = self.get_object()
        history = product.stock_history.select_related("created_by").all()
        page = self.paginate_queryset(history)

        if page is not None:
            serializer = StockHistorySerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = StockHistorySerializer(history, many=True)
        return Response(serializer.data)


class DashboardViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def list(self, request):
        total_products = Product.objects.count()
        active_products = Product.objects.filter(is_active=True).count()
        out_of_stock = Product.objects.filter(stock_quantity=0).count()
        print(out_of_stock)
        low_stock = Product.objects.filter(
            stock_quantity__lte=F("min_stock_level")
        ).count()
        total_categories = Category.objects.count()
        total_suppliers = Supplier.objects.count()

        stock_metrics = Product.objects.aggregate(
            total_stock_value=Sum(F("stock_quantity") * F("cost")),
            total_retail_value=Sum(F("stock_quantity") * F("price")),
            average_profit_margin=Avg((F("price") - F("cost")) / F("cost") * 100),
        )

        categories = Category.objects.annotate(
            product_count=Count("products"),
            active_product_count=Count("products", filter=Q(products__is_active=True)),
        ).values("id", "name", "product_count", "active_product_count")

        low_stock_products = Product.objects.filter(
            stock_quantity__lte=F("min_stock_level")
        ).select_related("category", "supplier")[:10]

        low_stock_data = ProductListSerializer(low_stock_products, many=True).data

        recent_activities = StockHistory.objects.select_related(
            "product", "created_by"
        ).order_by("-created_at")[:10]

        recent_activities_data = StockHistorySerializer(
            recent_activities, many=True
        ).data

        return Response(
            {
                "statistics": {
                    "total_products": total_products,
                    "active_products": active_products,
                    "out_of_stock": out_of_stock,
                    "low_stock": low_stock,
                    "total_categories": total_categories,
                    "total_suppliers": total_suppliers,
                },
                "financials": {
                    "total_stock_value": float(stock_metrics["total_stock_value"] or 0),
                    "total_retail_value": float(
                        stock_metrics["total_retail_value"] or 0
                    ),
                    "average_profit_margin": float(
                        stock_metrics["average_profit_margin"] or 0
                    ),
                },
                "category_distribution": list(categories),
                "low_stock_alerts": low_stock_data,
                "recent_activities": recent_activities_data,
            }
        )
