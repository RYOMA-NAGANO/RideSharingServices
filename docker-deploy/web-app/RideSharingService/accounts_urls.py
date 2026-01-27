from django.urls import path
from .accounts_views import signup, login_view, logout_view, settings

app_name = "accounts"

urlpatterns = [
    path("signup/", signup, name="signup"),
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    path("settings/", settings, name="settings"),
]
