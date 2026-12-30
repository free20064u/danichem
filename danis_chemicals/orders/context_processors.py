from .models import StaffNotification


def staff_notifications(request):
    if not request.user.is_authenticated or not (
        request.user.is_owner_admin or request.user.is_salesperson
    ):
        return {}

    unread = StaffNotification.objects.filter(
        recipient=request.user,
        read_at__isnull=True,
    )
    return {
        'staff_unread_notification_count': unread.count(),
        'staff_unread_notifications': unread.select_related('order')[:5],
    }
