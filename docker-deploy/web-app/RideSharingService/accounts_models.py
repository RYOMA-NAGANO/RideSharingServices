from django.db import models


class UserAccount(models.Model):
    user_id = models.AutoField(primary_key=True)

    email = models.EmailField(unique=True, null=False, blank=False)

    name = models.CharField(max_length=150, null=False, blank=False)

    password = models.CharField(max_length=128, null=False, blank=False)

    is_driver = models.BooleanField(default=False, null=False, blank=False)

    class Meta:
        db_table = "user" 

    def __str__(self):
        return f"{self.user_id}:{self.email}"


class Vehicle(models.Model):
    """
    Vehicle info (2nd table) created only when user becomes a driver.
    """

    vehicle_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(UserAccount, on_delete=models.CASCADE, db_column="user_id")

    vehicle_number = models.CharField(max_length=20)  # license plate number
    vehicle_type = models.CharField(max_length=100)
    max_passengers = models.IntegerField()
    special_vehicle_info = models.TextField(blank=True, null=True)
    is_valid = models.BooleanField(default=True)

    class Meta:
        db_table = "vehicles"

    def __str__(self):
        return f"Vehicle({self.vehicle_id}) for {self.user.email}"

