
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0007_doctor_owner_botanswer'),
    ]

    operations = [
        migrations.AddField(
            model_name='medicine',
            name='unit',
            field=models.CharField(choices=[('tablet', 'Tablet'), ('capsule', 'Capsule'), ('ml', 'ml'), ('drops', 'Drops'), ('spoon', 'Spoon'), ('puff', 'Puff'), ('injection', 'Injection')], default='tablet', max_length=10),
        ),
        migrations.AlterField(
            model_name='medicine',
            name='dose_amount',
            field=models.DecimalField(decimal_places=2, default=1, max_digits=6),
        ),
        migrations.AlterField(
            model_name='medicine',
            name='quantity',
            field=models.DecimalField(decimal_places=2, max_digits=7),
        ),
    ]
