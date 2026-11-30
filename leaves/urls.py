
from django.urls import path
from . import views

urlpatterns = [
    path('', views.get_leaves, name='get-leaves'),

    path('create/', views.create_leave, name='create-leave'),

    path('<int:leave_id>/', views.get_leave_by_id, name='get-leave'),

    path(
        '<int:leave_id>/delete/',
        views.delete_leave,
        name='delete-leave'
    ),

    path('pending/', views.get_pending_leaves, name='pending-leaves'),

    path(
        '<int:leave_id>/approve/',
        views.approve_leave,
        name='approve-leave'
    ),

    path(
        '<int:leave_id>/reject/',
        views.reject_leave,
        name='reject-leave'
    ),
]
