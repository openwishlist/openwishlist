import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("account_auth", "0002_initial"),
        ("wishlist", "0001_initial"),
    ]

    operations = [
        migrations.RenameModel(
            old_name="Wishlist",
            new_name="List",
        ),
        migrations.RenameModel(
            old_name="WishlistItem",
            new_name="ListItem",
        ),
        migrations.RenameModel(
            old_name="WishlistMembership",
            new_name="ListMembership",
        ),
        migrations.RemoveConstraint(
            model_name="listmembership",
            name="unique_wishlist_membership",
        ),
        migrations.RenameField(
            model_name="listitem",
            old_name="wishlist",
            new_name="list",
        ),
        migrations.RenameField(
            model_name="listmembership",
            old_name="wishlist",
            new_name="list",
        ),
        migrations.AlterField(
            model_name="listmembership",
            name="user",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="list_memberships",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterField(
            model_name="listitem",
            name="title",
            field=models.CharField(blank=True, max_length=200),
        ),
        migrations.AddField(
            model_name="listitem",
            name="currency",
            field=models.CharField(blank=True, max_length=3),
        ),
        migrations.AddField(
            model_name="listitem",
            name="in_stock",
            field=models.BooleanField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name="ListItemHistory",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("price", models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True)),
                ("currency", models.CharField(blank=True, max_length=3)),
                ("in_stock", models.BooleanField(blank=True, null=True)),
                ("recorded_at", models.DateTimeField(auto_now_add=True)),
                (
                    "item",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="history",
                        to="wishlist.listitem",
                    ),
                ),
            ],
            options={
                "ordering": ("recorded_at", "pk"),
            },
        ),
        migrations.AddConstraint(
            model_name="listmembership",
            constraint=models.UniqueConstraint(fields=("list", "user"), name="unique_list_membership"),
        ),
    ]
