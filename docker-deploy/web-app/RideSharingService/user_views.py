from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.mail import send_mail
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_http_methods

from .accounts_models import UserAccount, Vehicle
from .accounts_views import login_required_custom
from .user_forms import RideRequestForm
from .user_models import Ride, RideParticipant, RideStatus
from .common_choices import VEHICLE_TYPE_CHOICES

from django.db.models import Q, Sum

from django.utils import timezone


def send_ride_confirmed_emails(ride):
    participants = RideParticipant.objects.filter(
        ride=ride,
        role__in=[RideParticipant.ROLE_OWNER, RideParticipant.ROLE_SHARER],
    ).exclude(
        status=RideStatus.CANCELLED
    ).select_related("user")

    emails = sorted({p.user.email for p in participants if p.user and p.user.email})
    if not emails:
        return

    subject = f"Ride {ride.ride_id} confirmed"
    body = (
        "Your ride has been confirmed by a driver.\n\n"
        f"Ride ID: {ride.ride_id}\n"
        f"Departure: {ride.departure}\n"
        f"Destination: {ride.destination}\n"
        f"Start time: {ride.start_time}\n"
        f"Please open APP to see details of your ride.\n"
    )
    send_mail(
        subject,
        body,
        settings.DEFAULT_FROM_EMAIL,
        emails,
        fail_silently=True,
    )


def send_sharer_cancellation_emails(ride, sharer_emails, reason):
    emails = sorted({email for email in sharer_emails if email})
    if not emails:
        return

    subject = f"Ride {ride.ride_id} sharing cancelled"
    body = (
        "Your sharing request has been cancelled because the ride was updated by the owner.\n\n"
        f"Ride ID: {ride.ride_id}\n"
        f"Departure: {ride.departure}\n"
        f"Destination: {ride.destination}\n"
        f"Start time: {ride.start_time}\n"
    )
    if reason:
        body += f"\nReason: {reason}\n"
    send_mail(
        subject,
        body,
        settings.DEFAULT_FROM_EMAIL,
        emails,
        fail_silently=True,
    )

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

    # Only validate after a search attempt
    if not request.GET:
        return render(request, "user_search.html", context)

    if not (departure and destination and earliest and latest and passengers_raw):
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

        participants_agg = RideParticipant.objects.filter(
            ride=ride
        ).exclude(
            status__in=[RideStatus.CANCELLED, RideStatus.CLOSED]
        ).exclude(
            role=RideParticipant.ROLE_DRIVER
        ).aggregate(total=Sum('number'))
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
    participants_agg = RideParticipant.objects.filter(
        ride=ride
    ).exclude(
        status__in=[RideStatus.CANCELLED, RideStatus.CLOSED]
    ).exclude(
        role=RideParticipant.ROLE_DRIVER
    ).aggregate(total=Sum('number'))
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


@login_required_custom
@require_http_methods(["GET"])
def driver_search(request):
    if not request.session.get("is_driver"):
        return redirect("/accounts/user/")

    user_id = request.session.get("user_id")
    context = {
        "user_name": request.session.get("user_name"),
        "user_email": request.session.get("user_email"),
    }

    vehicle = Vehicle.objects.filter(user_id=user_id, is_valid=True).order_by("-vehicle_id").first()
    if not vehicle:
        context["form_errors"] = "Please complete your driver settings and vehicle info first."
        context["rides"] = []
        return render(request, "driver_search.html", context)

    rides = Ride.objects.filter(status=RideStatus.OPEN).select_related("owner")
    results = []
    for ride in rides:
        if ride.owner_id == user_id:
            continue
        participants_agg = RideParticipant.objects.filter(
            ride=ride
        ).exclude(
            status__in=[RideStatus.CANCELLED, RideStatus.CLOSED]
        ).exclude(
            role=RideParticipant.ROLE_DRIVER
        ).aggregate(total=Sum("number"))
        current_total = participants_agg["total"] or 0

        type_matches = (not ride.vehicle_type) or (ride.vehicle_type == vehicle.vehicle_type)
        capacity_ok = current_total <= vehicle.max_passengers
        special_required = (ride.special_vehicle_info or "").strip()
        vehicle_special = (vehicle.special_vehicle_info or "").strip()
        special_matches = (not special_required) or (special_required.lower() in vehicle_special.lower())

        ride.current_total_passengers = current_total
        ride.type_matches = type_matches
        ride.capacity_ok = capacity_ok
        ride.special_matches = special_matches
        ride.can_accept = type_matches and capacity_ok and special_matches

        if not ride.can_accept:
            continue
        results.append(ride)

    context.update({
        "rides": results,
        "vehicle": vehicle,
    })
    return render(request, "driver_search.html", context)


@login_required_custom
@require_http_methods(["POST"])
def accept_ride(request, ride_id):
    if not request.session.get("is_driver"):
        return redirect("/accounts/user/")

    user_id = request.session.get("user_id")
    ride = get_object_or_404(Ride, pk=ride_id)

    if ride.status != RideStatus.OPEN:
        messages.error(request, "This ride is not open for acceptance.")
        return redirect("/driver/search/")

    if ride.owner_id == user_id:
        messages.error(request, "You cannot accept your own ride.")
        return redirect("/driver/search/")

    vehicle = Vehicle.objects.filter(user_id=user_id, is_valid=True).order_by("-vehicle_id").first()
    if not vehicle:
        messages.error(request, "Please complete your driver settings and vehicle info first.")
        return redirect("/accounts/settings/")

    if ride.vehicle_type and ride.vehicle_type != vehicle.vehicle_type:
        messages.error(request, "This ride does not match your vehicle type.")
        return redirect("/driver/search/")

    participants_agg = RideParticipant.objects.filter(
        ride=ride
    ).exclude(
        status__in=[RideStatus.CANCELLED, RideStatus.CLOSED]
    ).exclude(
        role=RideParticipant.ROLE_DRIVER
    ).aggregate(total=Sum("number"))
    current_total = participants_agg["total"] or 0

    if current_total > vehicle.max_passengers:
        messages.error(request, "Your vehicle cannot fit this ride's passengers.")
        return redirect("/driver/search/")

    ride.vehicle = vehicle
    ride.status = RideStatus.CONFIRMED
    ride.save()

    RideParticipant.objects.filter(
        ride=ride
    ).exclude(
        status=RideStatus.CANCELLED
    ).update(status=RideStatus.CONFIRMED)

    RideParticipant.objects.get_or_create(
        ride=ride,
        user_id=user_id,
        role=RideParticipant.ROLE_DRIVER,
        defaults={"number": 1, "status": RideStatus.CONFIRMED},
    )

    send_ride_confirmed_emails(ride)

    messages.success(request, "Ride accepted and confirmed.")
    return redirect("/history/")


def _build_participant_summary(ride):
    participants = list(
        RideParticipant.objects.filter(ride=ride).select_related("user").order_by("id")
    )

    latest_by_user_role = {}
    for p in participants:
        latest_by_user_role[(p.user_id, p.role)] = p

    unique_participants = list(latest_by_user_role.values())
    active_participants = [p for p in unique_participants if p.status != RideStatus.CANCELLED]

    def _split(rows):
        owner = next((p for p in rows if p.role == RideParticipant.ROLE_OWNER), None)
        driver = next((p for p in rows if p.role == RideParticipant.ROLE_DRIVER), None)
        sharers = [p for p in rows if p.role == RideParticipant.ROLE_SHARER]
        return owner, driver, sharers

    owner, driver, sharers = _split(active_participants)
    all_owner, all_driver, all_sharers = _split(unique_participants)

    total_passengers = sum(
        p.number for p in active_participants if p.role != RideParticipant.ROLE_DRIVER
    )
    total_all_passengers = sum(
        p.number for p in unique_participants if p.role != RideParticipant.ROLE_DRIVER
    )
    return {
        "participants": active_participants,
        "owner": owner,
        "driver": driver,
        "sharers": sharers,
        "all_owner": all_owner,
        "all_driver": all_driver,
        "all_sharers": all_sharers,
        "total_passengers": total_passengers,
        "total_all_passengers": total_all_passengers,
    }


@login_required_custom
@require_http_methods(["GET", "POST"])
def ride_history(request):
    user_id = request.session.get("user_id")
    is_driver = bool(request.session.get("is_driver"))
    context = {
        "user_name": request.session.get("user_name"),
        "user_email": request.session.get("user_email"),
        "is_driver": is_driver,
        "passenger_range": list(range(1, 11)),
        "vehicle_type_options": VEHICLE_TYPE_CHOICES,
    }

    if request.method == "POST":
        action = request.POST.get("action")
        ride_id = request.POST.get("ride_id")
        ride = get_object_or_404(Ride, pk=ride_id)

        if action == "update_ride":
            if ride.owner_id != user_id:
                messages.error(request, "Only the ride owner can update this ride.")
                return redirect("/history/")
            if ride.status != RideStatus.OPEN:
                messages.error(request, "Only open rides can be updated.")
                return redirect("/history/")

            form = RideRequestForm(request.POST)
            if not form.is_valid():
                messages.error(request, "Please correct the ride update fields.")
                return redirect("/history/")

            new_departure = form.cleaned_data["departure"].strip()
            new_destination = form.cleaned_data["destination"].strip()
            new_start_time = form.cleaned_data["required_arrival"]
            new_vehicle_type = form.cleaned_data.get("vehicle_type") or ""
            new_special_requests = form.cleaned_data.get("special_requests") or ""

            changed_fields = []
            if ride.departure != new_departure:
                changed_fields.append("departure address")
            if ride.destination != new_destination:
                changed_fields.append("destination address")
            if ride.start_time != new_start_time:
                changed_fields.append("required arrival time")
            if ride.vehicle_type != new_vehicle_type:
                changed_fields.append("vehicle type")
            if (ride.special_vehicle_info or "") != new_special_requests:
                changed_fields.append("special requests")

            sharer_emails = list(
                RideParticipant.objects.filter(
                    ride=ride,
                    role=RideParticipant.ROLE_SHARER,
                ).exclude(
                    status=RideStatus.CANCELLED
                ).select_related("user").values_list("user__email", flat=True)
            )

            ride.departure = new_departure
            ride.destination = new_destination
            ride.start_time = new_start_time
            ride.vehicle_type = new_vehicle_type
            ride.special_vehicle_info = new_special_requests
            ride.allow_share = bool(form.cleaned_data.get("allow_share", False))
            ride.save()

            RideParticipant.objects.filter(
                ride=ride,
                role=RideParticipant.ROLE_OWNER,
                user_id=user_id,
            ).update(number=form.cleaned_data["owner_party_size"])

            # Cancel existing sharers when the owner updates the ride request.
            reason = ""
            if changed_fields:
                reason = "Owner edited " + ", ".join(changed_fields)
            RideParticipant.objects.filter(
                ride=ride,
                role=RideParticipant.ROLE_SHARER,
            ).exclude(
                status=RideStatus.CANCELLED
            ).update(
                status=RideStatus.CANCELLED,
                cancelled_by_owner=True,
                cancelled_reason=reason,
            )

            send_sharer_cancellation_emails(ride, sharer_emails, reason)

            messages.success(request, "Ride request updated.")
            return redirect("/history/")

        if action == "complete_ride":
            is_driver_participant = RideParticipant.objects.filter(
                ride=ride,
                user_id=user_id,
                role=RideParticipant.ROLE_DRIVER,
            ).exists()
            if not is_driver_participant:
                messages.error(request, "Only the assigned driver can complete this ride.")
                return redirect("/history/")
            if ride.status != RideStatus.CONFIRMED:
                messages.error(request, "Only confirmed rides can be marked complete.")
                return redirect("/history/")

            ride.status = RideStatus.CLOSED
            ride.save()
            RideParticipant.objects.filter(
                ride=ride
            ).exclude(
                status=RideStatus.CANCELLED
            ).update(status=RideStatus.CLOSED)
            messages.success(request, "Ride marked as complete.")
            return redirect("/history/")

        if action == "cancel_share":
            sharer_qs = RideParticipant.objects.filter(
                ride=ride,
                user_id=user_id,
                role=RideParticipant.ROLE_SHARER,
            )
            if not sharer_qs.exists():
                messages.error(request, "Only sharers can cancel their ride request.")
                return redirect("/history/")
            if ride.status != RideStatus.OPEN:
                messages.error(request, "Sharers can only cancel while the ride is open.")
                return redirect("/history/")

            sharer_qs.update(
                status=RideStatus.CANCELLED,
                cancelled_by_owner=False,
                cancelled_reason="",
            )
            messages.success(request, "Your sharing request has been cancelled.")
            return redirect("/history/")

        if action == "cancel_ride":
            if ride.owner_id != user_id:
                messages.error(request, "Only the ride owner can cancel this ride.")
                return redirect("/history/")
            if ride.status != RideStatus.OPEN:
                messages.error(request, "Only open rides can be cancelled.")
                return redirect("/history/")
            ride.status = RideStatus.CANCELLED
            ride.save()
            RideParticipant.objects.filter(ride=ride).update(
                status=RideStatus.CANCELLED,
                cancelled_by_owner=True,
                cancelled_reason="Owner cancelled the ride",
            )
            messages.success(request, "Ride cancelled.")
            return redirect("/history/")

    all_rides = Ride.objects.filter(
        participants__user_id=user_id
    ).select_related("owner", "vehicle").distinct()

    open_rides = []
    confirmed_rides = []
    closed_rides = []
    cancelled_rides = []

    for ride in all_rides:
        summary = _build_participant_summary(ride)
        user_participants = list(RideParticipant.objects.filter(ride=ride, user_id=user_id))
        roles = []
        for p in user_participants:
            if p.role not in roles:
                roles.append(p.role)
        is_driver_role = RideParticipant.ROLE_DRIVER in roles
        is_sharer_role = RideParticipant.ROLE_SHARER in roles
        is_owner_role = RideParticipant.ROLE_OWNER in roles

        participant_status = ride.status
        cancelled_by_owner = False
        cancelled_reason = ""
        if user_participants:
            latest_participant = sorted(user_participants, key=lambda p: p.id, reverse=True)[0]
            participant_status = latest_participant.status
            cancelled_by_owner = bool(latest_participant.cancelled_by_owner)
            cancelled_reason = (latest_participant.cancelled_reason or "").strip()

        if ride.status == RideStatus.CANCELLED:
            status_label = "CANCELLED BY OWNER"
        elif participant_status == RideStatus.CANCELLED:
            if cancelled_by_owner:
                status_label = "CANCELLED BY OWNER"
                if cancelled_reason:
                    status_label = f"CANCELLED BY OWNER EDITING {cancelled_reason.upper()}"
            else:
                status_label = "CANCELLED (YOU)"
        else:
            status_label = "CANCELLED"

        is_cancelled = participant_status == RideStatus.CANCELLED or ride.status == RideStatus.CANCELLED
        ride_context = {
            "ride": ride,
            "summary": summary,
            "roles": roles,
            "can_edit": ride.status == RideStatus.OPEN and is_owner_role,
            "can_cancel": ride.status == RideStatus.OPEN and is_owner_role,
            "can_cancel_share": bool(is_sharer_role and ride.status == RideStatus.OPEN),
            "can_complete": ride.status == RideStatus.CONFIRMED and is_driver_role,
            "status_label": status_label,
            "user_cancelled": participant_status == RideStatus.CANCELLED
            and not cancelled_by_owner
            and ride.status != RideStatus.CANCELLED,
            "is_cancelled": is_cancelled,
        }

        if is_cancelled:
            cancelled_rides.append(ride_context)
        elif ride.status == RideStatus.OPEN:
            open_rides.append(ride_context)
        elif ride.status == RideStatus.CONFIRMED:
            confirmed_rides.append(ride_context)
        elif ride.status == RideStatus.CLOSED:
            closed_rides.append(ride_context)

    context.update({
        "open_rides": open_rides,
        "confirmed_rides": confirmed_rides,
        "closed_rides": closed_rides,
        "cancelled_rides": cancelled_rides,
    })

    return render(request, "ride_history.html", context)