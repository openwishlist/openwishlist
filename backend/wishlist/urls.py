from django.urls import path

from .views import (
    ListDetailView,
    ListItemDetailView,
    ListItemHistoryView,
    ListItemListView,
    ListListView,
    ProductSearchView,
)

urlpatterns = [
    path("lists/", ListListView.as_view(), name="list-list"),
    path("lists/<uuid:list_uuid>/", ListDetailView.as_view(), name="list-detail"),
    path("lists/<uuid:list_uuid>/items/", ListItemListView.as_view(), name="list-item-list"),
    path("lists/<uuid:list_uuid>/items/<uuid:item_uuid>/", ListItemDetailView.as_view(), name="list-item-detail"),
    path("lists/<uuid:list_uuid>/items/<uuid:item_uuid>/history/", ListItemHistoryView.as_view(), name="list-item-history"),
    path("products/search/", ProductSearchView.as_view(), name="product-search"),
    # Keep the original API paths working for existing clients.
    path("wishlists/", ListListView.as_view(), name="wishlist-list"),
    path("wishlists/<uuid:list_uuid>/", ListDetailView.as_view(), name="wishlist-detail"),
    path("wishlists/<uuid:list_uuid>/items/", ListItemListView.as_view(), name="wishlist-item-list"),
    path("wishlists/<uuid:list_uuid>/items/<uuid:item_uuid>/", ListItemDetailView.as_view(), name="wishlist-item-detail"),
    path("wishlists/<uuid:list_uuid>/items/<uuid:item_uuid>/history/", ListItemHistoryView.as_view(), name="wishlist-item-history"),
]
