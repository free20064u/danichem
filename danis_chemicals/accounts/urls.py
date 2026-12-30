# accounts/urls.py
from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.StaffLoginView.as_view(), name='login'),
    path('logout/', views.staff_logout, name='logout'),
    path('password-change/', views.StaffPasswordChangeView.as_view(), name='password_change'),
    path('salespeople/', views.AdminSalespersonCreateView.as_view(), name='salespeople'),
]