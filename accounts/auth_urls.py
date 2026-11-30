from django.urls import path
from . import auth_views

urlpatterns = [
    path('register/', auth_views.register_user, name='register'),
    path('login/', auth_views.login_user, name='login'),
    path('refresh/', auth_views.refresh_token_view, name='token_refresh'),
    path('logout/', auth_views.logout_user, name='logout'),
    path('me/', auth_views.current_user, name='current_user'),
]