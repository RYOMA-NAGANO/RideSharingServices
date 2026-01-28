from django.db import models

class RideStatus(models.TextChoices):
    OPEN = 'OPEN', 'Open'
    CANCELLED = 'CANCELLED', 'Cancelled'
    CONFIRMED = 'CONFIRMED', 'Confirmed'
    CLOSED = 'CLOSED', 'Closed'

class Ride(models.Model):
    """
    """
    ride_id = models.AutoField(primary_key=True)

    vehicle = models.ForeignKey(
        'Vehicle',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='rides',
        db_column='vehicle_id'
    )

    vehicle_type = models.CharField(max_length=100)
    special_vehicle_info = models.TextField(blank=True, null=True)

    start_time = models.DateTimeField(null=False)  # departure time
    departure = models.CharField(max_length=255, null=False)
    destination = models.CharField(max_length=255, null=False)

    owner = models.ForeignKey(
        'UserAccount',
        on_delete=models.CASCADE,
        null=False,
        related_name='rides_owned',
        db_column='owner_id'
    )

    allow_share = models.BooleanField(default=False, null=False)
    status = models.CharField(
        max_length=20,
        choices=RideStatus.choices,
        default=RideStatus.OPEN,
        null=False,
        db_index=True
    )

    class Meta:
        db_table = 'rides'

    def __str__(self):
        return f"Ride {self.ride_id} by User {self.owner_id} ({self.status})"


class RideParticipant(models.Model):
    ROLE_OWNER = 'OWNER'
    ROLE_SHARER = 'SHARER'
    ROLE_DRIVER = 'DRIVER'
    ROLE_CHOICES = [
        (ROLE_OWNER, 'Owner'),
        (ROLE_SHARER, 'Sharer'),
        (ROLE_DRIVER, 'Driver'),
    ]

    ride = models.ForeignKey(
        'Ride',
        on_delete=models.CASCADE,
        related_name='participants',
        db_column='ride_id'
    )
    user = models.ForeignKey(
        'UserAccount',
        on_delete=models.CASCADE,
        related_name='ride_participations',
        db_column='user_id'
    )

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_OWNER, null=False)
    number = models.PositiveIntegerField(default=1, null=False)
    status = models.CharField(max_length=20, choices=RideStatus.choices, default=RideStatus.OPEN, null=False)
    cancelled_by_owner = models.BooleanField(default=False)
    cancelled_reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = 'ride_participants'

    def __str__(self):
        return f"Ride {self.ride_id} - User {self.user_id} ({self.role}, {self.number})"