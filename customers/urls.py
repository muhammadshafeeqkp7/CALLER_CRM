from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('live/', views.live, name='live'),
    path('upload/', views.upload, name='upload'),
    path('api/call/', views.call_popup, name='call_popup'),
    path('api/webhook/<slug:event>/', views.webhook, name='webhook'),
    path('customers/', views.customers, name='customers'),
    path('customers/new/', views.customer_edit, name='customer_new'),
    path('customers/export/', views.export, name='export'),
    path('customers/<int:pk>/', views.customer_edit, name='customer'),
    path('customers/<int:pk>/delete/', views.customer_delete, name='customer_delete'),
    path('customers/<int:pk>/call/', views.click_to_call, name='click_to_call'),
    path('reports/', views.reports, name='reports'),
    path('customers/<int:pk>/done/', views.followup_done, name='followup_done'),
    path('test-call/', views.test_call, name='test_call'),
    path('users/', views.users, name='users'),
    path('profile/', views.profile, name='profile'),
]
