# orders/urls.py
from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    # Salesperson & Shared Counter Routes
    path('pos/', views.SalespersonPOSView.as_view(), name='salesperson_pos'),
    path('online-queue/', views.OnlineOrdersQueueView.as_view(), name='online_queue'),
    path(
        'notifications/<int:notification_id>/read/',
        views.MarkStaffNotificationReadView.as_view(),
        name='notification_read',
    ),

    # Administrator / Owner Restricted Routes
    path('admin-dashboard/', views.AdminDashboardView.as_view(), name='admin_dashboard'),
    path('inventory-alerts/low-stock/', views.AdminLowStockAlertsView.as_view(), name='admin_low_stock_alerts'),
    path('inventory-alerts/near-expiry/', views.AdminNearExpiryAlertsView.as_view(), name='admin_near_expiry_alerts'),
    path('categories/', views.AdminCategoryManagementView.as_view(), name='admin_categories'),
    path('categories/add/', views.AdminCategoryCreateView.as_view(), name='category_add'),
    path('medicine-names/', views.AdminMedicineNameManagementView.as_view(), name='admin_medicines'),
    path('medicines/add/', views.AdminMedicineNameCreateView.as_view(), name='medicine_name_add'),
    path('inventory/', views.AdminStockManagementView.as_view(), name='admin_stock'),
    path('inventory/add/', views.AdminProductCreateView.as_view(), name='product_add'),
    path('inventory/restock/<int:product_id>/', views.AdminBatchRestockView.as_view(), name='product_restock'),
    path('audit-reports/', views.AdminSalesAuditView.as_view(), name='admin_reports'),
]