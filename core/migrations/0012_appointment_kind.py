
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0011_profile_avatar"),
    ]

    operations = [
        migrations.AddField(
            model_name="appointment",
            name="kind",
            field=models.CharField(
                choices=[
                    ("medical", "Medical"),
                    ("general", "General"),
                    ("reminder", "Reminder"),
                ],
                default="medical",
                max_length=10,
            ),
        ),
    ]
