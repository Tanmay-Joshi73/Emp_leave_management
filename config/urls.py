
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),

    path('api/users/', include('accounts.urls')),

    path('api/auth/', include('accounts.auth_urls')),

    path('api/leaves/', include('leaves.urls')),
]
