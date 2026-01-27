# user_forms.py
from django import forms
from django.utils import timezone
from .common_choices import VEHICLE_TYPE_CHOICES, MAX_PASSENGER_CHOICES

class RideRequestForm(forms.Form):
    departure = forms.CharField(
        max_length=255,
        label="Departure address",
        widget=forms.TextInput(attrs={"placeholder": "Enter departure address", "class": "form-input"})
    )

    destination = forms.CharField(
        max_length=255,
        label="Destination address",
        widget=forms.TextInput(attrs={"placeholder": "Enter destination address", "class": "form-input"})
    )

    required_arrival = forms.DateTimeField(
        label="Required arrival (date & time)",
        input_formats=["%Y-%m-%d %H:%M"],
        widget=forms.DateTimeInput(
            format="%Y-%m-%d %H:%M",
            attrs={
                "type": "text",
                "class": "form-input js-datetime",
                "placeholder": "YYYY-MM-DD HH:MM",
                "inputmode": "numeric",
                "lang": "en-US",
            },
        ),
        help_text="Enter date & time in English format: YYYY-MM-DD HH:MM."
    )

    owner_party_size = forms.ChoiceField(
        label="Total passengers (your party)",
        choices=[(n, n) for n in MAX_PASSENGER_CHOICES],
        initial="1",
        widget=forms.Select(attrs={"class": "form-input"})
    )

    vehicle_type = forms.ChoiceField(
        label="Preferred vehicle type (optional)",
        choices=[("", "Select a vehicle type")] + [(option, option) for option in VEHICLE_TYPE_CHOICES],
        required=False,
        widget=forms.Select(attrs={"class": "form-input"})
    )

    special_requests = forms.CharField(
        required=False,
        label="Special requests (optional)",
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-input", "placeholder": "Any other info - e.g. wheelchair access, luggage"})
    )

    allow_share = forms.BooleanField(
        required=False,
        label="Allow other passengers to join this ride",
        initial=False
    )

    def clean_required_arrival(self):
        dt = self.cleaned_data['required_arrival']
        if timezone.is_naive(dt):
            dt = timezone.make_aware(dt, timezone.get_current_timezone())
        if dt < timezone.now():
            raise forms.ValidationError("Required arrival must be in the future.")
        return dt

    def clean_owner_party_size(self):
        val = self.cleaned_data.get('owner_party_size')
        try:
            return int(val)
        except Exception:
            raise forms.ValidationError("Invalid passenger count.")
