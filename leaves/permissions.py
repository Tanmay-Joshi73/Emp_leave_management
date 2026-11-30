from rest_framework.permissions import BasePermission, SAFE_METHODS

from accounts.models import User
from .models import Leave


def is_admin(user):
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or user.is_staff or user.role == User.Role.ADMIN)
    )


def is_manager(user):
    return bool(user and user.is_authenticated and user.role == User.Role.MANAGER)


class IsManagerOrAdmin(BasePermission):
    """
    Allows only Managers and Admins to approve or reject leaves.
    Managers cannot approve or reject their own leave.
    """
    message = 'Only managers or admins can perform this action.'

    def has_permission(self, request, view):
        return is_admin(request.user) or is_manager(request.user)

    def has_object_permission(self, request, view, obj):
        if is_admin(request.user):
            return True

        if is_manager(request.user):
            if obj.employee == request.user:
                self.message = 'Managers cannot approve or reject their own leave.'
                return False
            if obj.employee.role != User.Role.EMPLOYEE:
                self.message = 'Managers can only approve or reject employee leaves.'
                return False
            return True

        return False


class LeaveObjectPermission(BasePermission):
    """
    - Admin: full access to all leaves.
    - Manager: can view all leaves; can delete only their own PENDING leaves.
    - Employee: can view only their own leaves; can delete only their own PENDING leaves.
    """
    message = 'You do not have permission to perform this action on this leave.'

    def has_object_permission(self, request, view, obj):
        user = request.user

        if is_admin(user):
            return True

        if request.method in SAFE_METHODS:
            if is_manager(user):
                return True
            return obj.employee == user

        if request.method == 'DELETE':
            if obj.employee != user:
                self.message = 'You can only delete your own leave requests.'
                return False
            if obj.status != Leave.Status.PENDING:
                self.message = 'Only PENDING leaves can be deleted.'
                return False
            return True

        return False

