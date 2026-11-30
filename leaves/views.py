from django.db import transaction
from rest_framework import generics, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from .models import Leave
from .permissions import IsManagerOrAdmin, LeaveObjectPermission, is_admin, is_manager
from .serializers import LeaveSerializer


class LeavePagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100


class LeaveListCreateView(generics.ListCreateAPIView):
    """
    GET /api/leaves/  - List leaves (Employees see only their own; Managers/Admins see all)
    POST /api/leaves/ - Create a new leave request for the authenticated user
    """
    serializer_class = LeaveSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = LeavePagination
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['reason', 'employee__name', 'employee__email', 'leave_type', 'status']
    ordering_fields = ['created_at', 'start_date', 'end_date', 'status', 'leave_type', 'id']
    ordering = ['-created_at']

    def get_queryset(self):
        queryset = Leave.objects.select_related('employee', 'approved_by').all()
        user = self.request.user

        if not (is_admin(user) or is_manager(user)):
            queryset = queryset.filter(employee=user)

        status_param = self.request.query_params.get('status')
        if status_param:
            queryset = queryset.filter(status=status_param.strip().upper())

        leave_type_param = self.request.query_params.get('leave_type')
        if leave_type_param:
            queryset = queryset.filter(leave_type=leave_type_param.strip().upper())

        employee_param = self.request.query_params.get('employee')
        if employee_param:
            try:
                employee_id = int(employee_param)
            except ValueError:
                raise ValidationError({'employee': 'employee filter must be a valid integer ID.'})
            queryset = queryset.filter(employee_id=employee_id)

        return queryset

    def perform_create(self, serializer):
        serializer.save(employee=self.request.user)


class LeaveDetailView(generics.RetrieveDestroyAPIView):
    """
    GET /api/leaves/{id}/    - Retrieve a leave request
    DELETE /api/leaves/{id}/ - Delete a leave request (Employees/Managers: own PENDING only; Admin: any)
    """
    queryset = Leave.objects.select_related('employee', 'approved_by').all()
    serializer_class = LeaveSerializer
    permission_classes = [IsAuthenticated, LeaveObjectPermission]
    lookup_url_kwarg = 'leave_id'


# GET /api/leaves/pending/
@api_view(['GET'])
@permission_classes([IsAuthenticated, IsManagerOrAdmin])
def get_pending_leaves(request):
    queryset = Leave.objects.select_related('employee', 'approved_by').filter(
        status=Leave.Status.PENDING
    ).order_by('-created_at')

    if not is_admin(request.user):
        queryset = queryset.filter(employee__role=User.Role.EMPLOYEE)

    serializer = LeaveSerializer(queryset, many=True)
    return Response({
        'success': True,
        'count': queryset.count(),
        'data': serializer.data,
    })


class LeaveStatusUpdateView(APIView):
    """
    PATCH /api/leaves/{id}/approve/ or /reject/
    Only Managers (for others' leaves) and Admins can approve/reject PENDING leaves.
    Once APPROVED or REJECTED, a leave cannot be modified again.
    """
    permission_classes = [IsAuthenticated, IsManagerOrAdmin]
    target_status = None

    def patch(self, request, leave_id):
        with transaction.atomic():
            try:
                leave = (
                    Leave.objects.select_for_update()
                    .select_related('employee', 'approved_by')
                    .get(id=leave_id)
                )
            except Leave.DoesNotExist:
                return Response({
                    'success': False,
                    'message': 'Leave not found',
                }, status=status.HTTP_404_NOT_FOUND)

            self.check_object_permissions(request, leave)

            if leave.status != Leave.Status.PENDING:
                return Response({
                    'success': False,
                    'message': 'An APPROVED or REJECTED leave cannot be modified again.',
                }, status=status.HTTP_400_BAD_REQUEST)

            leave.status = self.target_status
            leave.approved_by = request.user
            leave.save(update_fields=['status', 'approved_by'])

        serializer = LeaveSerializer(leave)
        return Response({
            'success': True,
            'message': f'Leave {self.target_status.lower()} successfully',
            'data': serializer.data,
        }, status=status.HTTP_200_OK)
