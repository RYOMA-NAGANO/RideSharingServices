from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods
from django.contrib.auth.hashers import make_password, check_password
from django.contrib import messages
from django.db.utils import ProgrammingError

from .models import UserAccount, Vehicle
from .accounts_forms import SignUpForm, LoginForm


def _is_logged_in(request) -> bool:
    return bool(request.session.get("user_id"))


def login_required_custom(view_func):
    def wrapper(request, *args, **kwargs):
        if not _is_logged_in(request):
            return redirect("/accounts/login/")
        return view_func(request, *args, **kwargs)
    return wrapper


@require_http_methods(["GET", "POST"])
def signup(request):
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"].strip()
            name = form.cleaned_data["name"].strip()
            raw_password = form.cleaned_data["password"]

            if UserAccount.objects.filter(email__iexact=email).exists():
                form.add_error("email", "Email already registered.")
            else:
                user = UserAccount.objects.create(
                    email=email,
                    name=name,
                    password=make_password(raw_password), 
                    is_driver=False,
                )
                request.session["user_id"] = user.user_id
                request.session["user_email"] = user.email
                request.session["user_name"] = user.name
                request.session["is_driver"] = user.is_driver
                return redirect("/")
    else:
        form = SignUpForm()

    return render(request, "accounts/signup.html", {"form": form})


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"].strip()
            raw_password = form.cleaned_data["password"]

            try:
                user = UserAccount.objects.get(email__iexact=email)
            except UserAccount.DoesNotExist:
                user = None

            if user is None or not check_password(raw_password, user.password):
                form.add_error(None, "Invalid email or password.")
            else:
                request.session["user_id"] = user.user_id
                request.session["user_email"] = user.email
                request.session["user_name"] = user.name
                request.session["is_driver"] = user.is_driver
                return redirect("/")
    else:
        form = LoginForm()

    return render(request, "registration/login.html", {"form": form})


@require_http_methods(["POST"])
def logout_view(request):
    request.session.flush()
    return redirect("/accounts/login/")


@login_required_custom
def home(request):
    is_driver = bool(request.session.get("is_driver"))
    if is_driver:
        return redirect("/accounts/driver/")
    return redirect("/accounts/request-ride/")


@login_required_custom
@require_http_methods(["GET"])
def rider_home(request):
    context = {
        "user_name": request.session.get("user_name"),
        "user_email": request.session.get("user_email"),
        "is_driver": bool(request.session.get("is_driver")),
    }
    return render(request, "home.html", context)


@login_required_custom
@require_http_methods(["GET", "POST"])
def request_ride(request):
    if request.session.get("is_driver"):
        return redirect("/accounts/driver/")
    if request.method == "POST":
        messages.success(request, "Ride request submitted. Looking for drivers now.")
    return render(request, "request_ride.html")


@login_required_custom
@require_http_methods(["GET"])
def driver_home(request):
    if not request.session.get("is_driver"):
        return redirect("/accounts/request-ride/")
    context = {
        "user_name": request.session.get("user_name"),
        "user_email": request.session.get("user_email"),
    }
    return render(request, "driver_home.html", context)


@login_required_custom
@require_http_methods(["GET", "POST"])
def settings(request):
    user_id = request.session.get("user_id")
    user = UserAccount.objects.get(user_id=user_id)
    vehicle_type_options = [
        "Sedan",
        "SUV",
        "Hatchback",
        "Coupe",
        "Convertible",
        "Minivan",
        "Pickup Truck",
        "Van",
        "Wagon",
        "Motorcycle",
        "Other",
    ]
    max_passenger_options = list(range(1, 11))

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        password = request.POST.get("password", "").strip()
        is_driver = request.POST.get("is_driver") == "on"

        if not name:
            messages.error(request, "Name cannot be empty.")
            return redirect("/accounts/settings/")

        user.name = name
        if password:
            user.password = make_password(password)
        user.is_driver = is_driver

        if is_driver:
            vehicle_number = request.POST.get("vehicle_number", "").strip()
            vehicle_type = request.POST.get("vehicle_type", "").strip()
            max_passengers_raw = request.POST.get("max_passengers", "").strip()
            special_vehicle_info = request.POST.get("special_vehicle_info", "").strip()

            if not vehicle_number or not vehicle_type or not max_passengers_raw:
                messages.error(
                    request,
                    "When driver status is Approved, license plate number, vehicle type, and max passengers are required.",
                )
                return redirect("/accounts/settings/")

            try:
                max_passengers = int(max_passengers_raw)
            except ValueError:
                messages.error(request, "Max passengers must be a number.")
                return redirect("/accounts/settings/")
            if max_passengers <= 0:
                messages.error(request, "Max passengers must be greater than 0.")
                return redirect("/accounts/settings/")

            try:
                vehicle, _created = Vehicle.objects.get_or_create(user=user, defaults={
                    "vehicle_number": vehicle_number,
                    "vehicle_type": vehicle_type,
                    "max_passengers": max_passengers,
                    "special_vehicle_info": special_vehicle_info,
                })
                if not _created:
                    vehicle.vehicle_number = vehicle_number
                    vehicle.vehicle_type = vehicle_type
                    vehicle.max_passengers = max_passengers
                    vehicle.special_vehicle_info = special_vehicle_info
                    vehicle.save()
            except ProgrammingError:
                messages.error(
                    request,
                    "Vehicle table is missing. Please run migrations and try again.",
                )
                return redirect("/accounts/settings/")
        # else:
        #     try:
        #         Vehicle.objects.filter(user=user).delete()
        #     except ProgrammingError:
        #         pass

        user.save()
        
        request.session["user_name"] = user.name
        request.session["is_driver"] = user.is_driver

        messages.success(request, "Settings saved successfully!")
        return redirect("/accounts/home/")

    context = {
        'user_name': user.name,
        'user_email': user.email,
        'is_driver': user.is_driver,
        'vehicle_type_options': vehicle_type_options,
        'max_passenger_options': max_passenger_options,
    }

    try:
        vehicle = Vehicle.objects.get(user=user)
        context.update({
            'vehicle_number': vehicle.vehicle_number,
            'vehicle_type': vehicle.vehicle_type,
            'max_passengers': vehicle.max_passengers,
            'special_vehicle_info': vehicle.special_vehicle_info or '',
        })
    except (Vehicle.DoesNotExist, ProgrammingError):
        context.update({
            'vehicle_number': '',
            'vehicle_type': '',
            'max_passengers': '',
            'special_vehicle_info': '',
        })

    return render(request, "accounts/settings.html", context)
