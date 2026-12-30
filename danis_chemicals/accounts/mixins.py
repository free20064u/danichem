# accounts/mixins.py
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import redirect


class PasswordChangeRequiredMixin:
    def dispatch(self, request, *args, **kwargs):
        user = request.user
        if (
            user.is_authenticated
            and user.must_change_password
            and request.resolver_match.view_name != 'accounts:password_change'
        ):
            return redirect('accounts:password_change')
        return super().dispatch(request, *args, **kwargs)


class StaffRequiredMixin(PasswordChangeRequiredMixin, LoginRequiredMixin):
    """Allows any authenticated Danis Chemicals staff member (Salesperson or Admin)."""
    login_url = 'accounts:login'


class AdminOwnerRequiredMixin(PasswordChangeRequiredMixin, LoginRequiredMixin, UserPassesTestMixin):
    """Restricts inventory edits, pricing, restocks, and full financial reports to Owner/Admin."""
    login_url = 'accounts:login'

    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.is_owner_admin