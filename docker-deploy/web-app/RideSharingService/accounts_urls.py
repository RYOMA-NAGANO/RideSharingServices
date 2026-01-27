from django.urls import path
from .accounts_views import signup, login_view, logout_view, settings, request_ride, driver_home, rider_home

app_name = "accounts"

urlpatterns = [
    path("signup/", signup, name="signup"),
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    path("settings/", settings, name="settings"),
    path("request-ride/", request_ride, name="request_ride"),
    path("driver/", driver_home, name="driver_home"),
    path("home/", rider_home, name="home"),
]
