from django.urls import path
from .accounts_views import signup, login_view, logout_view, settings, user_home, driver_home, rider_home

app_name = "accounts"

urlpatterns = [
    path("", login_view, name="index"),
    path("signup/", signup, name="signup"),
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    path("settings/", settings, name="settings"),
    path("user/", user_home, name="user_home"),
    path("driver/", driver_home, name="driver_home"),
    path("home/", rider_home, name="home"),
]
