from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("wishlist", "0002_rename_wishlists_and_track_items"),
    ]

    operations = [
        migrations.AddField(
            model_name="listitem",
            name="description",
            field=models.TextField(blank=True),
        ),
    ]
