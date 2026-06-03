from django.contrib import admin
from django.urls import path, include
from django.http import HttpResponse

def server_status(request):
    return HttpResponse("Hello From Server")

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', server_status),
    path('api/', include('api.urls')),
]
