from django.urls import path
from . import views
from .models import Leave

urlpatterns = [
    path('', views.LeaveListCreateView.as_view(), name='leaves-list-create'),

    path('<int:leave_id>/', views.LeaveDetailView.as_view(), name='leave-detail'),

    path('pending/', views.get_pending_leaves, name='pending-leaves'),

    path(
        '<int:leave_id>/approve/',
        views.LeaveStatusUpdateView.as_view(target_status=Leave.Status.APPROVED),
        name='approve-leave'
    ),

    path(
        '<int:leave_id>/reject/',
        views.LeaveStatusUpdateView.as_view(target_status=Leave.Status.REJECTED),
        name='reject-leave'
    ),
]
