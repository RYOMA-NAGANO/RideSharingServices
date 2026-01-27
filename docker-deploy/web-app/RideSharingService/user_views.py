from django.contrib import messages
from django.shortcuts import render, redirect

from .accounts_models import UserAccount
from .accounts_views import login_required_custom
from .user_forms import RideRequestForm
from .user_models import Ride, RideParticipant


@login_required_custom
def request_ride(request):
    context = {
        "user_name": request.session.get("user_name"),
        "user_email": request.session.get("user_email"),
    }
    return render(request, "user_request.html", context)
    """
    Handle ride creation: the requesting user becomes the owner of the ride.
    """
    if request.method == "POST":
        form = RideRequestForm(request.POST)
        if form.is_valid():
            user_info = UserAccount.objects.get(email=request.session.get("user_email"))

            destination = form.cleaned_data['destination'].strip()
            departure = form.cleaned_data['departure'].strip()
            start_time = form.DateTimeField()
            owner = int(user_info.user_id)
            vehicle_type = form.cleaned_data.get('vehicle_type') or None
            special_requests = form.cleaned_data.get('special_requests') or None
            allow_share = bool(form.cleaned_data.get('allow_share', False))
            status = 'OPEN'

            # Build kwargs only for fields that exist on model to avoid unexpected kwarg errors.
            ride_kwargs = {
                "vehicle_type": vehicle_type,
                "special_vehicle_info": special_requests,
                "start_time": start_time,
                "departure": departure,
                "destination": destination,
                "owner": owner,
                "allow_share": allow_share,
                "status": status
            }

            ride = Ride.objects.create(**ride_kwargs)

            # create RideParticipant for owner (ensure number is int)
            try:
                rp = RideParticipant.objects.create(
                    status='OPEN',
                    user_id=owner,
                    role = 'OWNER',
                    number = int(form.cleaned_data['owner_party_size']),
                )
            except Exception:
                ride.delete()
                messages.error(request, "Failed to register you as ride participant. Please contact support.")
                return render(request, "user_request.html", {"form": form})

            messages.success(request, "Your ride request has been created. Other users can join if you've allowed sharing.")
            return redirect("accounts/user/")
        else:
            messages.error(request, "Failed to register you as ride participant. Please contact support.")

        return render(request, "user_request.html", {"form": form})
