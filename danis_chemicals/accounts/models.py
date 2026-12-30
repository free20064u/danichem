# accounts/models.py
from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):
    email = models.EmailField(unique=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    class Role(models.TextChoices):
        SALESPERSON = 'SALESPERSON', 'Salesperson (Counter POS)'
        ADMIN = 'ADMIN', 'Administrator / Owner'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.SALESPERSON,
    )
    phone = models.CharField(max_length=20, blank=True)
    must_change_password = models.BooleanField(default=False)

    @property
    def is_owner_admin(self):
        return self.is_superuser or self.role == self.Role.ADMIN

    @property
    def is_salesperson(self):
        return self.role == self.Role.SALESPERSON