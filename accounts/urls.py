from django.urls import path
from . import views

urlpatterns = [
    path('', views.users_collection, name='users_collection'),

    path(
        '<int:user_id>/',
        views.get_user_by_id,
        name='get_user_by_id'
    ),
]