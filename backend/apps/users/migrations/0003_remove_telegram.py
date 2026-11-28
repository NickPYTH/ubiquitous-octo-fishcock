from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("users", "0002_avatar"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="user",
            name="telegram_id",
        ),
        migrations.RemoveField(
            model_name="user",
            name="telegram_username",
        ),
    ]
