# accounts/views.py
from django import forms
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.crypto import get_random_string
from django.utils.text import slugify
from django.views import View

from .forms import SalespersonRegistrationForm, StaffPasswordChangeForm
from .mixins import AdminOwnerRequiredMixin


class EmailAuthenticationForm(AuthenticationForm):
    email = forms.EmailField(
        label='Email address',
        widget=forms.EmailInput(attrs={'autofocus': True}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields.pop('username')

    def clean(self):
        email = self.cleaned_data.get('email')
        password = self.cleaned_data.get('password')

        if email and password:
            users = list(
                get_user_model()._default_manager.filter(email__iexact=email)[:2]
            )
            if len(users) == 1:
                self.user_cache = authenticate(
                    self.request,
                    username=users[0].email,
                    password=password,
                )

            if self.user_cache is None:
                raise self.get_invalid_login_error()

            self.confirm_login_allowed(self.user_cache)

        return self.cleaned_data


class StaffLoginView(LoginView):
    template_name = 'staff/login.html'
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True

    def get_success_url(self):
        user = self.request.user
        if user.must_change_password:
            return reverse_lazy('accounts:password_change')
        if user.is_owner_admin:
            return reverse_lazy('orders:admin_dashboard')
        return reverse_lazy('orders:salesperson_pos')


class StaffPasswordChangeView(LoginRequiredMixin, PasswordChangeView):
    template_name = 'staff/password_change.html'
    form_class = StaffPasswordChangeForm
    success_url = reverse_lazy('orders:salesperson_pos')

    def form_valid(self, form):
        response = super().form_valid(form)
        self.request.user.must_change_password = False
        self.request.user.save(update_fields=['must_change_password'])
        messages.success(self.request, 'Your password has been updated.')
        return response


class AdminSalespersonCreateView(AdminOwnerRequiredMixin, View):
    template_name = 'staff/admin_salespeople.html'

    def get_context(self, form=None, **extra_context):
        user_model = get_user_model()
        context = {
            'form': form or SalespersonRegistrationForm(),
            'salespeople': user_model.objects.filter(
                role=user_model.Role.SALESPERSON,
            ).order_by('first_name', 'last_name', 'username'),
        }
        context.update(extra_context)
        return context

    def get(self, request):
        return render(request, self.template_name, self.get_context())

    @transaction.atomic
    def post(self, request):
        form = SalespersonRegistrationForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, self.get_context(form))

        user = form.save(commit=False)
        user_model = get_user_model()
        username_base = slugify(user.email.split('@', 1)[0]) or 'salesperson'
        username = username_base[:150]
        suffix = 1
        while user_model.objects.filter(username__iexact=username).exists():
            suffix += 1
            username = f'{username_base[:140]}-{suffix}'

        temporary_password = get_random_string(20)
        user.username = username
        user.role = user_model.Role.SALESPERSON
        user.must_change_password = True
        user.set_password(temporary_password)
        user.save()

        response = render(
            request,
            self.template_name,
            self.get_context(
                created_salesperson=user,
                temporary_password=temporary_password,
            ),
        )
        response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response['Pragma'] = 'no-cache'
        return response


def staff_logout(request):
    logout(request)
    return redirect('accounts:login')