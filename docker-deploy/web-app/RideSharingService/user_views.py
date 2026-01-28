from django import forms
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_http_methods

from .accounts_models import UserAccount
from .accounts_views import login_required_custom
from .user_forms import RideRequestForm
from .user_models import Ride, RideParticipant, RideStatus

from django.db.models import Q, Sum

from django.utils import timezone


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

class SharedRideSearchForm(forms.Form):
    departure = forms.CharField(max_length=255, required=False, label="departure place")
    destination = forms.CharField(max_length=255, required=False, label="destination place")
    earliest_arrival = forms.DateTimeField(required=False, label="destination",
                                           input_formats=["%Y-%m-%d %H:%M"],
                                           widget=forms.DateTimeInput(format="%Y-%m-%d %H:%M"))
    latest_arrival = forms.DateTimeField(required=False, label="latest_arrival",
                                         input_formats=["%Y-%m-%d %H:%M"],
                                         widget=forms.DateTimeInput(format="%Y-%m-%d %H:%M"))

    PASSENGER_CHOICES = [(i, str(i)) for i in range(1, 11)]
    passengers = forms.ChoiceField(choices=PASSENGER_CHOICES, required=False, label="passengers number, include user self")

@login_required_custom
@require_http_methods(["GET", "POST"])
def search_shared_rides(request):
    """
    Search shared rides and attach per-ride max selectable passengers.
    """
    user_id = request.session.get("user_id")
    context = {
        "user_name": request.session.get("user_name"),
        "user_email": request.session.get("user_email"),
        # passenger dropdown for search form (1..10)
        "passenger_range": list(range(1, 11)),
    }

    # you may already have a form; keep using it or fall back to GET parsing
    # For simplicity here, we will validate manually similar to previous approach
    departure = request.GET.get("departure", "").strip()
    destination = request.GET.get("destination", "").strip()
    earliest = request.GET.get("earliest_arrival")
    latest = request.GET.get("latest_arrival")
    passengers_raw = request.GET.get("passengers")
    try:
        passengers = int(passengers_raw) if passengers_raw else 1
    except ValueError:
        passengers = 1

    # don't allow completely empty searches (enforced previously)
    if not (departure or destination or earliest or latest or passengers_raw):
        context['form_errors'] = "Please fill all search fields to run the search."
        return render(request, "user_search.html", context)

    # Build basic filter: allow_share True and not CLOSED/CANCELLED
    base_q = Q(allow_share=True) & ~Q(status=RideStatus.CLOSED) & ~Q(status=RideStatus.CANCELLED)
    if departure:
        base_q &= Q(departure__icontains=departure)
    if destination:
        base_q &= Q(destination__icontains=destination)
    # parse earliest/latest strings to datetime if provided
    from django.utils.dateparse import parse_datetime
    earliest_dt = parse_datetime(earliest) if earliest else None
    latest_dt = parse_datetime(latest) if latest else None

    if earliest_dt and latest_dt and earliest_dt > latest_dt:
        context['form_errors'] = "Earliest arrival must be earlier than or equal to latest arrival."
        return render(request, "user_search.html", context)

    if earliest_dt:
        base_q &= Q(start_time__gte=earliest_dt)
    if latest_dt:
        base_q &= Q(start_time__lte=latest_dt)

    candidate_rides = Ride.objects.filter(base_q).select_related("vehicle", "owner")
    now = timezone.now()
    filtered = []
    for ride in candidate_rides:
        # skip past rides
        if ride.start_time < now:
            continue

        participants_agg = RideParticipant.objects.filter(ride=ride).exclude(status__in=[RideStatus.CANCELLED, RideStatus.CLOSED]).aggregate(total=Sum('number'))
        current_total = participants_agg['total'] or 0

        # skip if user already in this ride (so they don't join again)
        if user_id:
            already = RideParticipant.objects.filter(ride=ride, user_id=user_id).exclude(status__in=[RideStatus.CANCELLED, RideStatus.CLOSED]).exists()
            if already:
                continue

        if ride.status == RideStatus.OPEN:
            # max such that current_total + selected <= 10
            max_selectable = max(0, 10 - current_total)
        elif ride.status == RideStatus.CONFIRMED:
            if ride.vehicle is None:
                max_selectable = 0
            else:
                max_selectable = max(0, ride.vehicle.max_passengers - current_total)
        else:
            max_selectable = 0

        if max_selectable <=0:
            continue

        if passengers and passengers > 0:
            if passengers > max_selectable:
                continue

        # attach computed values to ride for template
        ride.current_total_passengers = current_total
        ride.max_selectable = max_selectable
        ride.can_join = max_selectable > 0
        ride.select_options = list(range(1, max_selectable + 1))
        filtered.append(ride)

    context['results'] = filtered
    context['q_departure'] = departure
    context['q_destination'] = destination
    context['q_earliest'] = earliest or ""
    context['q_latest'] = latest or ""
    context['q_passengers'] = passengers

    return render(request, "user_search.html", context)

@login_required_custom
@require_http_methods(["POST"])
def join_ride(request, ride_id):
    """
    Joining logic: validate requested passengers again server-side and create RideParticipant.
    """
    user_id = request.session.get("user_id")
    if not user_id:
        messages.error(request, "Please login first.")
        return redirect("/accounts/login/")

    ride = get_object_or_404(Ride, pk=ride_id)

    if ride.status not in [RideStatus.OPEN, RideStatus.CONFIRMED]:
        messages.error(request, "This ride cannot be joined (status: %s)." % ride.status)
        return redirect("search_shared_rides")

    if not ride.allow_share:
        messages.error(request, "This ride does not allow sharing.")
        return redirect("search_shared_rides")

    try:
        requested = int(request.POST.get("passengers", "1"))
        if requested <= 0:
            raise ValueError()
    except Exception:
        messages.error(request, "Invalid passenger count.")
        return redirect("search_shared_rides")

    # compute current_total again
    participants_agg = RideParticipant.objects.filter(ride=ride).exclude(status__in=[RideStatus.CANCELLED, RideStatus.CLOSED]).aggregate(total=Sum('number'))
    current_total = participants_agg['total'] or 0

    # check duplicate
    existing = RideParticipant.objects.filter(ride=ride, user_id=user_id).exclude(status__in=[RideStatus.CANCELLED, RideStatus.CLOSED]).first()
    if existing:
        messages.error(request, "You are already a participant of this ride.")
        return redirect("search_shared_rides")

    # compute server-side max_selectable
    if ride.status == RideStatus.OPEN:
        max_selectable = max(0, 10 - current_total)
    else:  # CONFIRMED
        if ride.vehicle is None:
            messages.error(request, "This confirmed ride has no vehicle info; cannot join.")
            return redirect("search_shared_rides")
        max_selectable = max(0, ride.vehicle.max_passengers - current_total)

    if requested > max_selectable:
        messages.error(request, f"Requested passengers exceed available seats (max available: {max_selectable}).")
        return redirect("search_shared_rides")

    # create participant
    user_obj = UserAccount.objects.get(user_id=user_id)
    RideParticipant.objects.create(
        ride=ride,
        user=user_obj,
        role=RideParticipant.ROLE_SHARER,
        number=requested,
        status=ride.status,  # match ride's status
    )

    messages.success(request, "You have successfully joined the ride.")
    return redirect("/history")