from django.shortcuts import render, redirect, get_object_or_404
from .forms import RegistrationForm, UserForm, UserProfileForm
from .models import Account, UserProfile
from django.contrib import messages, auth
from django.contrib.auth.decorators import login_required

from django.contrib.sites.shortcuts import get_current_site
from django.template.loader import render_to_string
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMessage

from carts.views import _cart_id
from carts.models import Cart, CartItem
from orders.models import Order, OrderProduct
from django.contrib.auth import update_session_auth_hash


# ---------------- REGISTER ----------------
def register(request):
    if request.method == 'POST':
        form = RegistrationForm(request.POST)

        if form.is_valid():
            first_name = form.cleaned_data['first_name']
            last_name = form.cleaned_data['last_name']
            phone_number = form.cleaned_data['phone_number']
            email = form.cleaned_data['email']
            password = form.cleaned_data['password']

            username = email.split('@')[0]

            user = Account.objects.create_user(
                first_name=first_name,
                last_name=last_name,
                email=email,
                username=username,
                password=password,
            )
            user.phone_number = phone_number
            user.is_active = False
            user.save()

            # Create user profile
            UserProfile.objects.create(user=user)

            # EMAIL VERIFICATION
            try:
                current_site = get_current_site(request)
                mail_subject = 'Please activate your account'
                message = render_to_string(
                    'accounts/account_verification_email.html',
                    {
                        'user': user,
                        'domain': current_site,
                        'uid': urlsafe_base64_encode(force_bytes(user.pk)),
                        'token': default_token_generator.make_token(user),
                    }
                )

                send_email = EmailMessage(mail_subject, message, to=[email])
                send_email.send()

                messages.success(
                    request,
                    'Registration successful. Please check your email to activate your account.'
                )

            except Exception as e:
                print("Email error:", e)
                messages.warning(
                    request,
                    'Account created, but email could not be sent.'
                )

            return redirect('login')

        else:
            for error in form.errors.values():
                messages.error(request, error)

    else:
        form = RegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


# ---------------- LOGIN ----------------
def login(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')

        user = auth.authenticate(email=email, password=password)

        if user is not None:
            try:
                cart = Cart.objects.get(cart_id=_cart_id(request))
                cart_items = CartItem.objects.filter(cart=cart)

                if cart_items.exists():
                    user_items = CartItem.objects.filter(user=user)

                    user_variations = []
                    user_item_ids = []

                    for item in user_items:
                        user_variations.append(list(item.variations.all()))
                        user_item_ids.append(item.id)

                    for item in cart_items:
                        variation = list(item.variations.all())

                        if variation in user_variations:
                            index = user_variations.index(variation)
                            user_item = CartItem.objects.get(id=user_item_ids[index])
                            user_item.quantity += item.quantity
                            user_item.save()
                            item.delete()
                        else:
                            item.user = user
                            item.save()

            except Cart.DoesNotExist:
                pass

            auth.login(request, user)
            messages.success(request, 'You are now logged in.')

            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url:
                return redirect(next_url)

            return redirect('dashboard')

        else:
            messages.error(request, 'Invalid login credentials')
            return redirect('login')

    return render(request, 'accounts/login.html')


# ---------------- LOGOUT ----------------
@login_required(login_url='login')
def logout(request):
    auth.logout(request)
    messages.success(request, 'You are logged out.')
    return redirect('login')


# ---------------- ACTIVATE ACCOUNT ----------------
def activate(request, uidb64, token):
    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = Account.objects.get(pk=uid)
    except:
        user = None

    if user and default_token_generator.check_token(user, token):
        user.is_active = True
        user.save()
        messages.success(request, 'Your account has been activated.')
        return redirect('login')

    messages.error(request, 'Invalid activation link.')
    return redirect('register')


# ---------------- DASHBOARD ----------------
@login_required(login_url='login')
def dashboard(request):
    orders = Order.objects.filter(
        user_id=request.user.id,
        is_ordered=True
    ).order_by('-created_at')

    userprofile = UserProfile.objects.get(user_id=request.user.id)

    return render(request, 'accounts/dashboard.html', {
        'orders_count': orders.count(),
        'userprofile': userprofile,
    })


# ---------------- FORGOT PASSWORD ----------------
def forgotPassword(request):
    if request.method == 'POST':
        email = request.POST['email']

        if Account.objects.filter(email=email).exists():
            user = Account.objects.get(email=email)

            try:
                current_site = get_current_site(request)
                mail_subject = 'Reset your password'
                message = render_to_string('accounts/reset_password_email.html', {
                    'user': user,
                    'domain': current_site,
                    'uid': urlsafe_base64_encode(force_bytes(user.pk)),
                    'token': default_token_generator.make_token(user),
                })

                EmailMessage(mail_subject, message, to=[email]).send()
                messages.success(request, 'Password reset email sent.')

            except Exception as e:
                print("Email error:", e)
                messages.error(request, 'Unable to send reset email.')

            return redirect('login')

        messages.error(request, 'Account does not exist.')
        return redirect('forgotPassword')

    return render(request, 'accounts/forgotPassword.html')


# ---------------- RESET PASSWORD ----------------
def resetpassword_validate(request, uidb64, token):
    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = Account.objects.get(pk=uid)
    except:
        user = None

    if user and default_token_generator.check_token(user, token):
        request.session['uid'] = uid
        messages.success(request, 'Please reset your password.')
        return redirect('resetPassword')

    messages.error(request, 'This link has expired.')
    return redirect('login')


def resetPassword(request):
    if request.method == 'POST':
        password = request.POST['password']
        confirm_password = request.POST['confirm_password']

        if password == confirm_password:
            uid = request.session.get('uid')
            user = Account.objects.get(pk=uid)
            user.set_password(password)
            user.save()
            messages.success(request, 'Password reset successful.')
            return redirect('login')

        messages.error(request, 'Passwords do not match.')
        return redirect('resetPassword')

    return render(request, 'accounts/resetPassword.html')


# ---------------- MY ORDERS ----------------
@login_required(login_url='login')
def my_orders(request):
    orders = Order.objects.filter(
        user=request.user,
        is_ordered=True
    ).order_by('-created_at')

    return render(request, 'accounts/my_orders.html', {'orders': orders})


# ---------------- EDIT PROFILE ----------------
@login_required(login_url='login')
def edit_profile(request):
    userprofile, created = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        user_form = UserForm(request.POST, instance=request.user)
        profile_form = UserProfileForm(
            request.POST,
            request.FILES,
            instance=userprofile
        )

        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, 'Your profile has been updated')
            return redirect('edit_profile')

    else:
        user_form = UserForm(instance=request.user)
        profile_form = UserProfileForm(instance=userprofile)

    return render(request, 'accounts/edit_profile.html', {
        'user_form': user_form,
        'profile_form': profile_form,
        'userprofile': userprofile,
    })


# ---------------- CHANGE PASSWORD ----------------
@login_required(login_url='login')
def change_password(request):
    if request.method == 'POST':
        current_password = request.POST['current_password']
        new_password = request.POST['new_password']
        confirm_password = request.POST['confirm_password']

        user = Account.objects.get(username__exact=request.user.username)

        if new_password == confirm_password:
            success = user.check_password(current_password)

            if success:
                user.set_password(new_password)
                user.save()
                update_session_auth_hash(request, user)
                messages.success(request, 'Password updated successfully')
                return redirect('change_password')
            else:
                messages.error(request, 'Please enter valid current password')
                return redirect('change_password')
        else:
            messages.error(request, 'Password does not match')
            return redirect('change_password')

    return render(request, 'accounts/change_password.html')


# ---------------- ORDER DETAIL ----------------
@login_required(login_url='login')
def order_detail(request, order_id):
    order_detail = OrderProduct.objects.filter(order__order_number=order_id)
    order = Order.objects.get(order_number=order_id)

    subtotal = 0
    for i in order_detail:
        subtotal += i.product_price * i.quantity

    context = {
        'order_detail': order_detail,
        'order': order,
        'subtotal': subtotal,
    }
    return render(request, 'accounts/order_detail.html', context)
