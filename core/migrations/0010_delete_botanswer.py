from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0009_alter_doctor_owner'),
    ]

    operations = [
        migrations.DeleteModel(
            name='BotAnswer',
        ),
    ]
