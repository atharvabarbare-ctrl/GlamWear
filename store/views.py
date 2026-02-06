from django.shortcuts import render, get_object_or_404, redirect
from .models import Product, ReviewRating,ProductGallery
from category.models import Category
from carts.models import CartItem
from carts.views import _cart_id
from django.core.paginator import Paginator
from django.db.models import Q
from .forms import ReviewForm
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from orders.models import OrderProduct


# ========================= STORE =========================
def store(request, category_slug=None):
    products = Product.objects.filter(is_available=True)
    categories = None

    if category_slug:
        categories = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category=categories)

    paginator = Paginator(products.order_by('id'), 3)
    page = request.GET.get('page')
    paged_products = paginator.get_page(page)

    context = {
        'products': paged_products,
        'product_count': products.count(),
    }
    return render(request, 'store/store.html', context)


# ========================= PRODUCT DETAIL =========================
def product_detail(request, category_slug, product_slug):
    single_product = get_object_or_404(
        Product,
        category__slug=category_slug,
        slug=product_slug,
        is_available=True
    )

    # check if product is in cart
    in_cart = CartItem.objects.filter(
        cart__cart_id=_cart_id(request),
        product=single_product
    ).exists()

    # check if user purchased this product
    orderproduct = False
    if request.user.is_authenticated:
        orderproduct = OrderProduct.objects.filter(
            user=request.user,
            product_id=single_product.id
        ).exists()

    # reviews
    reviews = ReviewRating.objects.filter(
        product_id=single_product.id,
        status=True
    )
    product_gallery = ProductGallery.objects.filter(product_id=single_product.id)
    context = {
        'single_product': single_product,
        'in_cart': in_cart,
        'orderproduct': orderproduct,
        'reviews': reviews,
        'product_gallery':product_gallery,
    }

    return render(request, 'store/product_detail.html', context)


# ========================= SEARCH =========================
def search(request):
    products = Product.objects.none()
    product_count = 0

    keyword = request.GET.get('keyword')
    if keyword:
        products = Product.objects.filter(
            Q(product_name__icontains=keyword) |
            Q(description__icontains=keyword),
            is_available=True
        ).order_by('-created_date')

        product_count = products.count()

    context = {
        'products': products,
        'product_count': product_count,
    }
    return render(request, 'store/store.html', context)


# ========================= SUBMIT REVIEW =========================
@login_required(login_url='login')
def submit_review(request, product_id):
    url = request.META.get('HTTP_REFERER')

    if request.method == 'POST':
        try:
            review = ReviewRating.objects.get(
                user=request.user,
                product_id=product_id
            )
            form = ReviewForm(request.POST, instance=review)

            if form.is_valid():
                form.save()
                messages.success(request, 'Thank you! Your review has been updated.')
            else:
                messages.error(request, 'Invalid review data.')

            return redirect(url)

        except ReviewRating.DoesNotExist:
            form = ReviewForm(request.POST)

            if form.is_valid():
                review = form.save(commit=False)
                review.product_id = product_id
                review.user = request.user
                review.ip = request.META.get('REMOTE_ADDR')
                review.save()
                messages.success(request, 'Thank you! Your review has been submitted.')
            else:
                messages.error(request, 'Invalid review data.')

            return redirect(url)

    return redirect(url)
