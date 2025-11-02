from django.contrib import admin
from django.utils.html import format_html
from .models import Category, Supplier, Product, StockHistory

class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'product_count', 'is_active', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('name', 'description')
    readonly_fields = ('created_at', 'updated_at')
    list_per_page = 20
    
    fieldsets = (
        (None, {
            'fields': ('name', 'description', 'image', 'is_active')
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def product_count(self, obj):
        return obj.products.count()
    product_count.short_description = 'Products'

@admin.register(Category)
class CategoryAdmin(CategoryAdmin):
    pass

class SupplierAdmin(admin.ModelAdmin):
    list_display = ('name', 'contact_person', 'email', 'phone', 'product_count', 'is_active', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('name', 'contact_person', 'email', 'phone')
    readonly_fields = ('created_at', 'updated_at')
    list_per_page = 20
    
    fieldsets = (
        ('Basic Info', {
            'fields': ('name', 'contact_person')
        }),
        ('Contact Info', {
            'fields': ('email', 'phone', 'address', 'website')
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def product_count(self, obj):
        return obj.products.count()
    product_count.short_description = 'Products'

@admin.register(Supplier)
class SupplierAdmin(SupplierAdmin):
    pass

class StockHistoryInline(admin.TabularInline):
    model = StockHistory
    extra = 0
    readonly_fields = ('action', 'quantity', 'previous_quantity', 'new_quantity', 'notes', 'created_by', 'created_at')
    can_delete = False
    
    def has_add_permission(self, request, obj):
        return False

class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'sku', 'category', 'supplier', 'price', 'cost', 
                   'stock_quantity', 'stock_status', 'is_active', 'created_at')
    list_filter = ('category', 'supplier', 'is_active', 'created_at')
    search_fields = ('name', 'sku', 'description', 'barcode')
    readonly_fields = ('created_at', 'updated_at', 'profit_margin_display', 
                      'stock_value_display', 'stock_status_display')
    list_editable = ('price', 'stock_quantity', 'is_active')
    list_per_page = 25
    inlines = [StockHistoryInline]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'sku', 'description', 'image')
        }),
        ('Categorization', {
            'fields': ('category', 'supplier')
        }),
        ('Pricing', {
            'fields': ('price', 'cost', 'profit_margin_display')
        }),
        ('Inventory', {
            'fields': ('stock_quantity', 'min_stock_level', 'max_stock_level', 
                      'stock_value_display', 'stock_status_display')
        }),
        ('Additional Details', {
            'fields': ('barcode', 'weight', 'dimensions'),
            'classes': ('collapse',)
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def stock_status(self, obj):
        if obj.is_out_of_stock:
            return format_html('<span style="color: red; font-weight: bold;">Out of Stock</span>')
        elif obj.is_low_stock:
            return format_html('<span style="color: orange; font-weight: bold;">Low Stock</span>')
        else:
            return format_html('<span style="color: green; font-weight: bold;">In Stock</span>')
    stock_status.short_description = 'Stock Status'
    
    def profit_margin_display(self, obj):
        return f"{obj.profit_margin:.1f}%"
    profit_margin_display.short_description = 'Profit Margin'
    
    def stock_value_display(self, obj):
        return f"${obj.stock_value:.2f}"
    stock_value_display.short_description = 'Stock Value'
    
    def stock_status_display(self, obj):
        if obj.is_out_of_stock:
            return "Out of Stock"
        elif obj.is_low_stock:
            return "Low Stock"
        return "In Stock"
    stock_status_display.short_description = 'Stock Status'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('category', 'supplier')
    
    def save_model(self, request, obj, form, change):
        # Auto-generate SKU if not provided
        if not obj.sku:
            category_prefix = obj.category.name[:3].upper() if obj.category else 'GEN'
            last_product = Product.objects.filter(category=obj.category).last()
            next_number = (last_product.id + 1) if last_product else 1
            obj.sku = f"{category_prefix}-{next_number:04d}"
        
        super().save_model(request, obj, form, change)

@admin.register(Product)
class ProductAdmin(ProductAdmin):
    pass

class StockHistoryAdmin(admin.ModelAdmin):
    list_display = ('product', 'action_display', 'quantity', 'previous_quantity', 
                   'new_quantity', 'created_by', 'created_at')
    list_filter = ('action', 'created_at', 'created_by')
    search_fields = ('product__name', 'product__sku', 'notes')
    readonly_fields = ('created_at',)
    list_per_page = 20
    date_hierarchy = 'created_at'
    
    fieldsets = (
        (None, {
            'fields': ('product', 'action', 'quantity', 'previous_quantity', 'new_quantity', 'notes')
        }),
        ('User Info', {
            'fields': ('created_by',)
        }),
        ('Timestamp', {
            'fields': ('created_at',)
        }),
    )
    
    def action_display(self, obj):
        action_colors = {
            'in': 'green',
            'out': 'red',
            'adjust': 'orange'
        }
        color = action_colors.get(obj.action, 'black')
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color,
            obj.get_action_display()
        )
    action_display.short_description = 'Action'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('product', 'created_by')
    
    def has_add_permission(self, request):
        # Stock history should only be created through stock updates
        return False
    
    def has_change_permission(self, request, obj=None):
        # Stock history should not be editable
        return False

@admin.register(StockHistory)
class StockHistoryAdmin(StockHistoryAdmin):
    pass

# Admin site customization
admin.site.site_header = "StockMaster Administration"
admin.site.site_title = "StockMaster Admin"
admin.site.index_title = "Welcome to StockMaster Inventory Management"