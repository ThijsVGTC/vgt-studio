"""
URL configuration for studio project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.views.static import serve
from django.shortcuts import redirect, render
from .etymology_list_views import etymology_list, etymology_page

def google_login_redirect(request):
    return redirect("/accounts/google/login/")

def logged_out(request):
    return render(request, "recordings/logged_out.html")

urlpatterns = [
    path('admin/', admin.site.urls),
    path("", include("recordings.urls")),
    path("gebarometer/", include("gebarometer.urls")),
    path("accounts/login/", google_login_redirect),
    path("accounts/", include("allauth.urls")),
    path("logged-out/", logged_out),
    path(
        "signbank/etymologie/",
        etymology_page,
        name="signbank_etymology_list",
    ),
    path(
        "signbank/etymologie/data/",
        etymology_list,
        name="signbank_etymology_data",
    ),
]

urlpatterns += [
    re_path(
        r"^media/(?P<path>.*)$",
        serve,
        {
            "document_root": settings.MEDIA_ROOT,
        },
    ),
]
