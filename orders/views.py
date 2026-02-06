from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.template.loader import render_to_string
from django.core.mail import EmailMessage

from carts.models import CartItem
from .forms import OrderForm
from .models import Order, Payment, OrderProduct

import datetime
import json


# ===================== PLACE ORDER =====================
@login_required(login_url='login')
def place_order(request):
    current_user = request.user
    cart_items = CartItem.objects.filter(user=current_user)

    if not cart_items.exists():
        return redirect('store')

    total = 0
    for item in cart_items:
        total += item.product.price * item.quantity

    tax = round((2 * total) / 100, 2)
    grand_total = round(total + tax, 2)

    if request.method == 'POST':
        form = OrderForm(request.POST)
        if form.is_valid():
            order = Order.objects.create(
                user=current_user,
                first_name=form.cleaned_data['first_name'],
                last_name=form.cleaned_data['last_name'],
                phone=form.cleaned_data['phone'],
                email=form.cleaned_data['email'],
                address_line_1=form.cleaned_data['address_line_1'],
                address_line_2=form.cleaned_data['address_line_2'],
                country=form.cleaned_data['country'],
                state=form.cleaned_data['state'],
                city=form.cleaned_data['city'],
                order_note=form.cleaned_data['order_note'],
                order_total=grand_total,
                tax=tax,
                ip=request.META.get('REMOTE_ADDR'),
            )

            # generate order number
            order.order_number = f"{datetime.date.today():%Y%m%d}{order.id}"
            order.save()

            context = {
                'order': order,
                'cart_items': cart_items,
                'total': total,
                'tax': tax,
                'grand_total': grand_total,
            }
            return render(request, 'orders/payments.html', context)

    return redirect('checkout')


# ===================== SAVE PAYMENT =====================
@csrf_exempt
def save_payment(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request'}, status=400)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    try:
        order = Order.objects.get(
            order_number=data.get('orderID'),
            is_ordered=False
        )
    except Order.DoesNotExist:
        return JsonResponse({'error': 'Order not found'}, status=400)

    # SAVE PAYMENT
    payment = Payment.objects.create(
        user=order.user,
        payment_id=data.get('transID'),
        payment_method=data.get('payment_method'),
        amount_paid=order.order_total,
        status=data.get('status'),
    )

    # UPDATE ORDER
    order.payment = payment
    order.is_ordered = True
    order.save()

    cart_items = CartItem.objects.filter(user=order.user)

    # CREATE ORDER PRODUCTS
    for item in cart_items:
        order_product = OrderProduct.objects.create(
            order=order,
            payment=payment,
            user=order.user,
            product=item.product,
            quantity=item.quantity,
            product_price=item.product.price,
            ordered=True,
        )

        if item.variations.exists():
            order_product.variations.set(item.variations.all())

        # reduce stock
        product = item.product
        product.stock -= item.quantity
        product.save()

    # clear cart
    cart_items.delete()
    request.session.pop('cart_id', None)

    # SEND EMAIL
    mail_subject = 'Thank you for your order'
    message = render_to_string('orders/order_recieved_email.html', {
        'user': order.user,
        'order': order,
    })
    EmailMessage(mail_subject, message, to=[order.user.email]).send()

    return JsonResponse({
        'success': True,
        'order_number': order.order_number,
        'transID': payment.payment_id,
    })


# ===================== ORDER COMPLETE =====================
@login_required(login_url='login')
def order_complete(request):
    order_number = request.GET.get('order_number')
    payment_id = request.GET.get('payment_id')

    if not order_number or not payment_id:
        return redirect('store')

    try:
        order = Order.objects.select_related('payment').get(
            order_number=order_number,
            payment__payment_id=payment_id,
            is_ordered=True,
            user=request.user
        )
    except Order.DoesNotExist:
        return redirect('store')

    ordered_products = OrderProduct.objects.filter(order=order)

    subtotal = 0
    for item in ordered_products:
        subtotal += item.product_price * item.quantity

    context = {
        'order': order,
        'ordered_products': ordered_products,
        'payment': order.payment,
        'subtotal': subtotal,
    }

    return render(request, 'orders/order_complete.html', context)
