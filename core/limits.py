"""Limits that slow down password guessing and chatbot flooding."""
import hashlib

from django.conf import settings
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import AuthenticationForm
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

# Wrong passwords allowed before a 15 minute wait: per username from one address, and per address
MAX_PER_ACCOUNT = 5
MAX_PER_ADDRESS = 20
LOCK_SECONDS = 15 * 60


def client_address(request):
    address = request.META.get('REMOTE_ADDR', 'unknown')
    if settings.SECURE_PROXY_SSL_HEADER:
        # On Render, Cloudflare sets this header itself. X-Forwarded-For can be faked by the visitor.
        address = request.META.get('HTTP_CF_CONNECTING_IP', address).strip()
    return address


class LimitedLoginMixin:
    def clean(self):
        address = client_address(self.request)
        name = self.cleaned_data.get('username', '').lower()
        account_key = 'login-' + hashlib.sha256(f'{address}|{name}'.encode()).hexdigest()
        address_key = f'login-ip-{address}'
        if cache.get(account_key, 0) >= MAX_PER_ACCOUNT or cache.get(address_key, 0) >= MAX_PER_ADDRESS:
            raise ValidationError(_('Too many wrong attempts. Please wait 15 minutes.'), code='locked')
        try:
            data = super().clean()
        except ValidationError:
            for key in (account_key, address_key):
                cache.add(key, 0, timeout=LOCK_SECONDS)
                cache.incr(key)
            raise
        cache.delete(account_key)
        return data


class LoginForm(LimitedLoginMixin, AuthenticationForm):
    pass


class AdminLoginForm(LimitedLoginMixin, AdminAuthenticationForm):
    pass
