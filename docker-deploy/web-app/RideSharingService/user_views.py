from django.contrib import messages
from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods

from .accounts_models import UserAccount
from .accounts_views import login_required_custom
from .user_forms import RideRequestForm
from .user_models import Ride, RideParticipant


@login_required_custom
@require_http_methods(["GET", "POST"])
def request_ride(request):
    """
    Handle ride creation: the requesting user becomes the owner of the ride.
    """
    context = {
        "user_name": request.session.get("user_name"),
        "user_email": request.session.get("user_email"),
    }

    if request.method == "POST":
        form = RideRequestForm(request.POST)
        if form.is_valid():
            user_info = UserAccount.objects.get(user_id=request.session.get("user_id"))

            destination = form.cleaned_data["destination"].strip()
            departure = form.cleaned_data["departure"].strip()
            start_time = form.cleaned_data["required_arrival"]
            vehicle_type = form.cleaned_data.get("vehicle_type") or ""
            special_requests = form.cleaned_data.get("special_requests") or ""
            allow_share = bool(form.cleaned_data.get("allow_share", False))

            ride = Ride.objects.create(
                vehicle_type=vehicle_type,
                special_vehicle_info=special_requests,
                start_time=start_time,
                departure=departure,
                destination=destination,
                owner=user_info,
                allow_share=allow_share,
                status="OPEN",
            )

            try:
                RideParticipant.objects.create(
                    ride=ride,
                    status="OPEN",
                    user=user_info,
                    role=RideParticipant.ROLE_OWNER,
                    number=form.cleaned_data["owner_party_size"],
                )
            except Exception:
                ride.delete()
                messages.error(request, "Failed to register you as ride participant. Please contact support.")
                context["form"] = form
                return render(request, "user_request.html", context)

            messages.success(
                request,
                "Your ride request has been created. Other users can join if you've allowed sharing.",
            )
            return redirect("/accounts/user/")
        else:
            messages.error(request, "Failed to register you as ride participant. Please contact support.")
    else:
        form = RideRequestForm()

    context["form"] = form
    return render(request, "user_request.html", context)
