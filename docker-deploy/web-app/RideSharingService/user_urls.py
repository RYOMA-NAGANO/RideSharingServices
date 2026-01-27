# RideSharingService/accounts_urls.py
from django.urls import path
from . import user_views

urlpatterns = [
    path("request/", user_views.request_ride, name="request_ride"),
]
