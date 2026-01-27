from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods
from django.contrib.auth.hashers import make_password, check_password

from .models import UserAccount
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
            is_driver = form.cleaned_data.get("is_driver", False)

            if UserAccount.objects.filter(email__iexact=email).exists():
                form.add_error("email", "Email already registered.")
            else:
                user = UserAccount.objects.create(
                    email=email,
                    name=name,
                    password=make_password(raw_password),  # HASH stored in `password`
                    is_driver=is_driver,
                )
                # login via session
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
    return render(request, "home.html")
