from django.urls import path
from . import views

urlpatterns = [
    path('place-order/', views.place_order, name='place_order'),
    path('save-payment/', views.save_payment, name='save_payment'),
    path('order_complete/',views.order_complete,name='order_complete'),
]
