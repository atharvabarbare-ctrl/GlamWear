from django.core.management.base import BaseCommand
from accounts.models import Account
import os

class Command(BaseCommand):
    help = 'Create or update superuser'

    def handle(self, *args, **kwargs):
        email = os.environ.get('ADMIN_EMAIL')
        username = os.environ.get('ADMIN_USERNAME')
        password = os.environ.get('ADMIN_PASSWORD')

        user = Account.objects.filter(email=email).first()

        if user:
            user.username = username
            user.set_password(password)
            user.first_name = 'Admin'
            user.last_name = 'User'
            user.is_admin = True
            user.is_staff = True
            user.is_superadmin = True
            user.is_active = True
            user.save()
            self.stdout.write(self.style.SUCCESS('Superuser updated'))
        else:
            Account.objects.create_superuser(
                first_name='Admin',
                last_name='User',
                email=email,
                username=username,
                password=password
            )
            self.stdout.write(self.style.SUCCESS('Superuser created'))
