from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("account_auth", "0002_initial"),
        ("wishlist", "0002_rename_wishlists_and_track_items"),
    ]

    operations = [
        migrations.RenameField(
            model_name="customuser",
            old_name="wishlists",
            new_name="lists",
        ),
    ]
