# RideSharingService/accounts_urls.py
from django.urls import path
from . import user_views

urlpatterns = [
    path("request/", user_views.request_ride, name="request_ride"),
    path("search/", user_views.search_shared_rides, name="search_shared_rides"),
    path("join/<int:ride_id>/", user_views.join_ride, name="join_ride"),
]
