import secrets
from decimal import Decimal

import requests
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from article_fetching.main import ArticleFetcher, ArticleFetchError
from web_search.main import WebSearch

from .models import List, ListItem, ListItemHistory, ListMembership, ListWebhook
from .notification_dispatch import dispatch_list_event
from .serializers import (
    ListItemHistorySerializer,
    ListItemSerializer,
    ListSerializer,
    ListWebhookSerializer,
)


def accessible_lists(user):
    return List.objects.filter(users=user)


def membership_for(user, user_list):
    return ListMembership.objects.filter(user=user, list=user_list).first()


def article_fields(article):
    return {
        "title": article.name,
        "url": article.url,
        "description": article.description or "",
        "image_url": article.image_url or "",
        "price": Decimal(str(article.price)).quantize(Decimal("0.01")),
        "currency": article.currency[:3].upper(),
        "in_stock": article.in_stock,
    }


class ListListView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request):
        return Response(ListSerializer(accessible_lists(request.user), many=True).data)

    def post(self, request):
        serializer = ListSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_list = serializer.save()
        ListMembership.objects.create(
            list=user_list,
            user=request.user,
            role=ListMembership.Role.OWNER,
        )
        return Response(ListSerializer(user_list).data, status=status.HTTP_201_CREATED)


class ListDetailView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self, request, list_uuid):
        return get_object_or_404(accessible_lists(request.user), uuid=list_uuid)

    def get(self, request, list_uuid):
        user_list = self.get_object(request, list_uuid)
        return Response({
            **ListSerializer(user_list).data,
            "items": ListItemSerializer(user_list.items.all(), many=True).data,
        })

    def patch(self, request, list_uuid):
        user_list = self.get_object(request, list_uuid)
        membership = membership_for(request.user, user_list)
        if not membership or not membership.can_manage():
            return Response({"detail": "Only list owners can change list settings."}, status=status.HTTP_403_FORBIDDEN)
        previous = {"name": user_list.name, "description": user_list.description}
        serializer = ListSerializer(user_list, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user_list = serializer.save()
        changed = {
            field: {"from": previous[field], "to": getattr(user_list, field)}
            for field in previous
            if previous[field] != getattr(user_list, field)
        }
        if changed:
            dispatch_list_event(
                user_list,
                event="list_edited",
                title=f"List updated: {user_list.name}",
                message=f"{request.user.name} updated this list.",
                link="/app/lists",
                metadata={"changes": changed, "actor": request.user.name},
            )
        return Response(serializer.data)

    def delete(self, request, list_uuid):
        user_list = self.get_object(request, list_uuid)
        membership = membership_for(request.user, user_list)
        if not membership or not membership.can_manage():
            return Response({"detail": "Only list owners can delete lists."}, status=status.HTTP_403_FORBIDDEN)
        user_list.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ListItemListView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get_list(self, request, list_uuid):
        return get_object_or_404(accessible_lists(request.user), uuid=list_uuid)

    def get(self, request, list_uuid):
        user_list = self.get_list(request, list_uuid)
        query = request.query_params.get("q", "").strip()
        items = user_list.items.all()
        if query:
            items = items.filter(Q(title__icontains=query) | Q(notes__icontains=query))
        return Response(ListItemSerializer(items, many=True).data)

    def post(self, request, list_uuid):
        user_list = self.get_list(request, list_uuid)
        membership = membership_for(request.user, user_list)
        if not membership or not membership.can_write():
            return Response({"detail": "You only have read access to this list."}, status=status.HTTP_403_FORBIDDEN)

        payload = request.data.copy()
        article = None
        url = str(payload.get("url", "")).strip()
        if url:
            try:
                article = ArticleFetcher().get_article_information_by_url(url)
            except ArticleFetchError as error:
                return Response({"url": str(error)}, status=status.HTTP_400_BAD_REQUEST)
            if article is None:
                return Response(
                    {"url": "No product name and price could be read from this page."},
                    status=status.HTTP_422_UNPROCESSABLE_ENTITY,
                )
            payload.update(article_fields(article))
        elif not str(payload.get("title", "")).strip():
            return Response(
                {"title": "Add a product link or enter a title."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ListItemSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        item = serializer.save(list=user_list)
        if article:
            ListItemHistory.objects.create(
                item=item,
                price=item.price,
                currency=item.currency,
                in_stock=item.in_stock,
            )
        dispatch_list_event(
            user_list,
            event="item_added",
            title=f"Product added: {item.title}",
            message=f"{request.user.name} added an item to {user_list.name}.",
            link=f"/app/lists/{user_list.uuid}/items/{item.uuid}",
            metadata={
                "item_uuid": str(item.uuid),
                "title": item.title,
                "url": item.url,
                "actor": request.user.name,
            },
        )
        return Response(ListItemSerializer(item).data, status=status.HTTP_201_CREATED)


class ListItemDetailView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self, request, list_uuid, item_uuid):
        return get_object_or_404(
            ListItem,
            list__uuid=list_uuid,
            list__users=request.user,
            uuid=item_uuid,
        )

    def get(self, request, list_uuid, item_uuid):
        item = self.get_object(request, list_uuid, item_uuid)
        return Response(ListItemSerializer(item).data)

    def patch(self, request, list_uuid, item_uuid):
        item = self.get_object(request, list_uuid, item_uuid)
        membership = membership_for(request.user, item.list)
        if not membership or not membership.can_write():
            return Response({"detail": "You only have read access to this list."}, status=status.HTTP_403_FORBIDDEN)
        tracked_fields = ("title", "url", "description", "notes", "image_url", "price", "currency", "in_stock", "priority", "status")
        previous = {field: getattr(item, field) for field in tracked_fields}
        serializer = ListItemSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        item = serializer.save()
        changed = {
            field: {"from": previous[field], "to": getattr(item, field)}
            for field in tracked_fields
            if previous[field] != getattr(item, field)
        }
        if changed:
            dispatch_list_event(
                item.list,
                event="item_edited",
                title=f"Product updated: {item.title}",
                message=f"{request.user.name} edited an item in {item.list.name}.",
                link=f"/app/lists/{item.list.uuid}/items/{item.uuid}",
                metadata={
                    "item_uuid": str(item.uuid),
                    "title": item.title,
                    "changes": changed,
                    "actor": request.user.name,
                },
            )
        return Response(serializer.data)

    def delete(self, request, list_uuid, item_uuid):
        item = self.get_object(request, list_uuid, item_uuid)
        membership = membership_for(request.user, item.list)
        if not membership or not membership.can_write():
            return Response({"detail": "You only have read access to this list."}, status=status.HTTP_403_FORBIDDEN)
        metadata = {
            "item_uuid": str(item.uuid),
            "title": item.title,
            "url": item.url,
            "actor": request.user.name,
        }
        item.delete()
        dispatch_list_event(
            item.list,
            event="item_removed",
            title=f"Product removed: {metadata['title']}",
            message=f"{request.user.name} removed an item from {item.list.name}.",
            link="/app/lists",
            metadata=metadata,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ListItemHistoryView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request, list_uuid, item_uuid):
        item = get_object_or_404(
            ListItem,
            list__uuid=list_uuid,
            list__users=request.user,
            uuid=item_uuid,
        )
        return Response(ListItemHistorySerializer(item.history.all(), many=True).data)


class ProductSearchView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request):
        query = str(request.data.get("query", "")).strip()
        if not query:
            return Response({"query": "Enter a product name to search."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            search = WebSearch()
            results = search.search_products(search.generate_search_query(query))
            products = search.fetch_product_informations_from_search_results(results)
        except (requests.exceptions.RequestException, ValueError) as error:
            return Response(
                {"detail": f"Product search failed: {error}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response({"products": products})


class AdminListView(APIView):
    permission_classes = (permissions.IsAdminUser,)

    def get(self, request):
        return Response(ListSerializer(List.objects.all(), many=True).data)


class AdminListWebhookListView(APIView):
    permission_classes = (permissions.IsAdminUser,)

    def get_list(self, list_uuid):
        return get_object_or_404(List, uuid=list_uuid)

    def get(self, request, list_uuid):
        user_list = self.get_list(list_uuid)
        return Response(ListWebhookSerializer(user_list.webhooks.all(), many=True).data)

    def post(self, request, list_uuid):
        user_list = self.get_list(list_uuid)
        serializer = ListWebhookSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        webhook = serializer.save(
            list=user_list,
            created_by=request.user,
            secret=secrets.token_urlsafe(32),
        )
        return Response(
            {**ListWebhookSerializer(webhook).data, "secret": webhook.secret},
            status=status.HTTP_201_CREATED,
        )


class AdminListWebhookDetailView(APIView):
    permission_classes = (permissions.IsAdminUser,)

    def get_object(self, list_uuid, webhook_uuid):
        return get_object_or_404(ListWebhook, list__uuid=list_uuid, uuid=webhook_uuid)

    def patch(self, request, list_uuid, webhook_uuid):
        webhook = self.get_object(list_uuid, webhook_uuid)
        serializer = ListWebhookSerializer(webhook, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, list_uuid, webhook_uuid):
        webhook = self.get_object(list_uuid, webhook_uuid)
        webhook.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
