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