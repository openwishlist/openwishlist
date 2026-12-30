import base64
import ipaddress
import os
import socket
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as package_version
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import serialization
from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from py_vapid import Vapid
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from wishlist.serializers import ListSerializer

from .models import (
    CustomUser,
    InstanceNotificationSettings,
    InstanceSettings,
    Notification,
    NotificationPreference,
    PushSubscription,
    UserAPIKey,
)
from .notification_types import NOTIFICATION_EVENT_LABELS
from .oidc import local_login_allowed, oidc_enabled
from .serializers import (
    AdminUserSerializer,
    CredentialResetSerializer,
    NotificationPreferenceSerializer,
    NotificationSerializer,
    PushSubscriptionCreateSerializer,
    PushSubscriptionSerializer,
    SignupSerializer,
    UserSerializer,
)


class SignupView(APIView):
    permission_classes = (permissions.AllowAny,)
    throttle_scope = "auth"

    def post(self, request):
        if not settings.ENABLE_SIGNUP or settings.DISABLE_LOCAL_LOGIN:
            # When public signup is disabled, return a 403 Forbidden response with an appropriate error message.
            return Response(
                {'error': 'Public signup is disabled for this instance'},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = SignupSerializer(data=request.data)
        if serializer.is_valid():
            # The serializer will create the user and assign an wishlist - When a user is invited to an existing wishlist, the wishlist can be deleted later when the user accepts the invitation
            user = serializer.save()
            # Required since the OIDC backend is installed next to the model backend.
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            return Response(
                {
                    'detail': 'Account created successfully',
                    'user': UserSerializer(user).data
                },
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    permission_classes = (permissions.AllowAny,)
    throttle_scope = "auth"

    def post(self, request):
        identifier = request.data.get('identifier') or request.data.get('username') or request.data.get('email')
        password = request.data.get('password')

        if not identifier or not password:
            return Response({'error': 'Missing credentials'}, status=status.HTTP_400_BAD_REQUEST)

        if '@' in identifier and not InstanceSettings.get_solo().allow_email_login:
            return Response(
                {'error': 'Email login is disabled for this instance'},
                status=status.HTTP_403_FORBIDDEN,
            )

        username = identifier
        if '@' in identifier:
            user_obj = CustomUser.objects.filter(email__iexact=identifier).first()
            if user_obj:
                username = user_obj.username

        # Checked before the password, so the response does not reveal whether it was correct.
        if not local_login_allowed(username):
            return Response(
                {'error': 'Local login is disabled for this instance'},
                status=status.HTTP_403_FORBIDDEN,
            )

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return Response({
                'detail': 'Successfully logged in',
                'user': UserSerializer(user).data
            })
        
        return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)


class LoginConfigView(APIView):
    """Public settings for the login and signup pages.

    Kept apart from the instance settings, which need a login: only the fields listed here are
    public, so a field added to the instance settings later never becomes public by accident.
    """
    permission_classes = (permissions.AllowAny,)

    def get(self, request):
        enabled = oidc_enabled()
        return Response({
            'oidc': {
                'enabled': enabled,
                'button_label': settings.OIDC_BUTTON_LABEL,
                'auto_redirect': enabled and settings.OIDC_AUTO_REDIRECT,
            },
            'local_login_enabled': not settings.DISABLE_LOCAL_LOGIN,
            'allow_email_login': InstanceSettings.get_solo().allow_email_login,
            'allow_signup': settings.ENABLE_SIGNUP and not settings.DISABLE_LOCAL_LOGIN,
        })


class CredentialResetView(APIView):
    throttle_scope = "auth"

    def post(self, request):
        serializer = CredentialResetSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            user = serializer.save()
            update_session_auth_hash(request, user)
            return Response({
                'detail': 'Credentials updated successfully',
                'user': UserSerializer(user).data,
            })
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserListView(APIView):
    """Listing and creating users (User management for instance admins)"""
    permission_classes = (permissions.IsAdminUser,)

    def get(self, request):
        users = CustomUser.objects.order_by('name', 'username')
        return Response(AdminUserSerializer(users, many=True).data)

    @transaction.atomic
    def post(self, request):
        serializer = AdminUserSerializer(data=request.data)
        if serializer.is_valid():
            return Response(AdminUserSerializer(serializer.save()).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# high security relevance: These settings apply for the whole instance (not specific wishlists)

class UserDetailView(APIView):
    """Retrieve, update, or delete a user (User management for instance admins)"""
    permission_classes = (permissions.IsAdminUser,)

    def patch(self, request, user_uuid):
        user = get_object_or_404(CustomUser, uuid=user_uuid)
        if user == request.user and request.data.get('is_superuser') is False:
            return Response({'error': 'You cannot remove your own administrator access.'}, status=status.HTTP_400_BAD_REQUEST)
        if user.is_superuser and request.data.get('is_superuser') is False and not CustomUser.objects.filter(is_superuser=True).exclude(pk=user.pk).exists():
            return Response({'error': 'The instance must keep at least one administrator.'}, status=status.HTTP_400_BAD_REQUEST)
        serializer = AdminUserSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            return Response(AdminUserSerializer(serializer.save()).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @transaction.atomic
    def delete(self, request, user_uuid):
        user = get_object_or_404(CustomUser, uuid=user_uuid)
        if user == request.user:
            return Response({'error': 'You cannot delete your own account.'}, status=status.HTTP_400_BAD_REQUEST)
        if user.is_superuser and not CustomUser.objects.filter(is_superuser=True).exclude(pk=user.pk).exists():
            return Response({'error': 'The instance must keep at least one administrator.'}, status=status.HTTP_400_BAD_REQUEST)
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({'detail': 'Successfully logged out'})

class GetCSRFTokenView(APIView):
    permission_classes = (permissions.AllowAny,)

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        """Setzt den 'csrftoken' Cookie im Browser."""
        return Response({'detail': 'CSRF cookie set'})

class MeView(APIView):
    permission_classes = (permissions.AllowAny,)

    def get(self, request):
        if not request.user.is_authenticated:
            return Response({'authenticated': False, 'user': None})
        
        return Response({
            'authenticated': True,
            'user': UserSerializer(request.user).data
        })


class SidebarView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request):
        app_version = os.environ.get('APP_VERSION')
        if not app_version:
            try:
                app_version = package_version('openwishlist')
            except PackageNotFoundError:
                app_version = '0.1.0'

        user_lists = request.user.lists.all().order_by('name')
        return Response({
            'user': {'name': request.user.name},
            'lists': ListSerializer(user_lists, many=True).data,
            'version': app_version,
        })


class NotificationListView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request):
        notifications = Notification.objects.filter(user=request.user, read=False)
        return Response(NotificationSerializer(notifications, many=True).data)


class NotificationDetailView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def patch(self, request, notification_uuid):
        notification = get_object_or_404(
            Notification,
            uuid=notification_uuid,
            user=request.user,
        )
        if request.data.get("read") is not True:
            return Response({"read": "Set read to true to dismiss this notification."}, status=status.HTTP_400_BAD_REQUEST)
        notification.read = True
        notification.save(update_fields=("read",))
        return Response(NotificationSerializer(notification).data)


def notification_sources_response(enabled_sources):
    return [
        {"id": source, "label": NOTIFICATION_EVENT_LABELS[source]}
        for source in enabled_sources
        if source in NOTIFICATION_EVENT_LABELS
    ]


class NotificationPreferencesView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request):
        preference, _ = NotificationPreference.objects.get_or_create(user=request.user)
        settings_row = InstanceNotificationSettings.get_solo()
        return Response({
            **NotificationPreferenceSerializer(preference).data,
            "available_sources": notification_sources_response(settings_row.enabled_sources),
            "push_configured": bool(settings_row.vapid_public_key and settings_row.vapid_private_key),
        })

    def patch(self, request):
        preference, _ = NotificationPreference.objects.get_or_create(user=request.user)
        settings_row = InstanceNotificationSettings.get_solo()
        payload = request.data.copy()
        if "enabled_sources" in payload:
            requested_sources = payload["enabled_sources"]
            if (
                not isinstance(requested_sources, list)
                or not all(isinstance(source, str) for source in requested_sources)
                or len(requested_sources) != len(set(requested_sources))
                or not set(requested_sources).issubset(settings_row.enabled_sources)
            ):
                return Response(
                    {"enabled_sources": "Choose only notification sources enabled for this instance."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if "push_enabled" in payload and not isinstance(payload["push_enabled"], bool):
            return Response({"push_enabled": "Provide a boolean value."}, status=status.HTTP_400_BAD_REQUEST)
        if payload.get("push_enabled") and not (
            settings_row.vapid_public_key and settings_row.vapid_private_key
        ):
            return Response(
                {"push_enabled": "Push notifications are not configured by the instance administrator."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = NotificationPreferenceSerializer(preference, data=payload, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({
            **serializer.data,
            "available_sources": notification_sources_response(settings_row.enabled_sources),
            "push_configured": bool(settings_row.vapid_public_key and settings_row.vapid_private_key),
        })


class PushConfigView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request):
        settings_row = InstanceNotificationSettings.get_solo()
        return Response({
            "public_key": settings_row.vapid_public_key,
            "configured": bool(settings_row.vapid_public_key and settings_row.vapid_private_key),
        })


def valid_push_endpoint(endpoint):
    parsed = urlsplit(endpoint)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        return False
    hostname = parsed.hostname.rstrip(".").lower()
    if hostname == "localhost" or hostname.endswith((".localhost", ".local", ".internal")):
        return False
    try:
        port = parsed.port or 443
    except ValueError:
        return False
    try:
        addresses = {ipaddress.ip_address(hostname)}
    except ValueError:
        try:
            addresses = {
                ipaddress.ip_address(result[4][0])
                for result in socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
            }
        except (OSError, ValueError):
            return False
    return bool(addresses) and all(address.is_global for address in addresses)


class PushSubscriptionListView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request):
        subscriptions = PushSubscription.objects.filter(user=request.user).order_by("created_at")
        return Response(PushSubscriptionSerializer(subscriptions, many=True).data)

    def post(self, request):
        serializer = PushSubscriptionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        endpoint = serializer.validated_data["endpoint"]
        if not valid_push_endpoint(endpoint):
            return Response(
                {"endpoint": "Push service endpoints must use HTTPS and resolve to a public address."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        existing = PushSubscription.objects.filter(endpoint=endpoint).first()
        if existing and existing.user_id != request.user.pk:
            return Response({"endpoint": "This push endpoint belongs to another account."}, status=status.HTTP_403_FORBIDDEN)
        subscription, _ = PushSubscription.objects.update_or_create(
            endpoint=endpoint,
            defaults={
                "user": request.user,
                "p256dh": serializer.validated_data["p256dh"],
                "auth": serializer.validated_data["auth"],
            },
        )
        return Response(PushSubscriptionSerializer(subscription).data, status=status.HTTP_201_CREATED)


class PushSubscriptionDetailView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def delete(self, request, subscription_uuid):
        subscription = get_object_or_404(
            PushSubscription,
            user=request.user,
            uuid=subscription_uuid,
        )
        subscription.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class InstanceNotificationSettingsView(APIView):
    permission_classes = (permissions.IsAdminUser,)

    def get(self, request):
        settings_row = InstanceNotificationSettings.get_solo()
        return Response({
            "enabled_sources": settings_row.enabled_sources,
            "available_sources": notification_sources_response(NOTIFICATION_EVENT_LABELS),
            "vapid_configured": bool(settings_row.vapid_public_key and settings_row.vapid_private_key),
            "vapid_public_key": settings_row.vapid_public_key,
            "vapid_subject": settings_row.vapid_subject,
        })

    def patch(self, request):
        settings_row = InstanceNotificationSettings.get_solo()
        if "enabled_sources" in request.data:
            sources = request.data["enabled_sources"]
            if (
                not isinstance(sources, list)
                or not all(isinstance(source, str) for source in sources)
                or len(sources) != len(set(sources))
                or not set(sources).issubset(NOTIFICATION_EVENT_LABELS)
            ):
                return Response({"enabled_sources": "Choose valid notification sources."}, status=status.HTTP_400_BAD_REQUEST)
            settings_row.enabled_sources = sources
        if "vapid_subject" in request.data:
            subject = str(request.data["vapid_subject"]).strip()
            if not (
                (subject.startswith("mailto:") and "@" in subject[7:])
                or (subject.startswith("https://") and bool(urlsplit(subject).hostname))
            ):
                return Response(
                    {"vapid_subject": "Use a mailto: address or an HTTPS URL."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            settings_row.vapid_subject = subject
        settings_row.save(update_fields=("enabled_sources", "vapid_subject"))
        return self.get(request)


class GenerateVapidKeysView(APIView):
    permission_classes = (permissions.IsAdminUser,)

    def post(self, request):
        settings_row = InstanceNotificationSettings.get_solo()
        key_pair = Vapid()
        key_pair.generate_keys()
        private_der = key_pair.private_key.private_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        public_point = key_pair.public_key.public_bytes(
            encoding=serialization.Encoding.X962,
            format=serialization.PublicFormat.UncompressedPoint,
        )
        settings_row.vapid_private_key = base64.urlsafe_b64encode(private_der).decode("ascii").rstrip("=")
        settings_row.vapid_public_key = base64.urlsafe_b64encode(public_point).decode("ascii").rstrip("=")
        settings_row.save(update_fields=("vapid_private_key", "vapid_public_key"))
        return Response({"configured": True, "public_key": settings_row.vapid_public_key})


class APIKeyListView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    @staticmethod
    def serialize(key):
        return {
            # The package primary key contains the stored hash; expose only the public prefix.
            "id": key.prefix, # Prefix is used for the URL and is unique, so it can serve as an identifier for the API key
            "name": key.name,
            "prefix": key.prefix,
            "created": key.created,
            "expiry_date": key.expiry_date,
            "revoked": key.revoked,
        }

    def get(self, request):
        keys = UserAPIKey.objects.filter(user=request.user).order_by("-created")
        return Response([self.serialize(key) for key in keys])

    def post(self, request):
        name = str(request.data.get("name", "")).strip()
        if not name:
            return Response({"name": "A name is required."}, status=status.HTTP_400_BAD_REQUEST)
        if len(name) > 50:
            return Response({"name": "Name must be 50 characters or fewer."}, status=status.HTTP_400_BAD_REQUEST)
        api_key, key = UserAPIKey.objects.create_key(name=name, user=request.user)
        return Response({**self.serialize(api_key), "key": key}, status=status.HTTP_201_CREATED)


class APIKeyDetailView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get_key(self, request, key_id):
        return get_object_or_404(UserAPIKey, prefix=key_id, user=request.user)

    def patch(self, request, key_id):
        """ Update the name of an existing API key."""
        api_key = self.get_key(request, key_id)
        name = str(request.data.get("name", "")).strip()
        if not name or len(name) > 50:
            return Response({"name": "Name must contain 1 to 50 characters."}, status=status.HTTP_400_BAD_REQUEST)
        api_key.name = name
        api_key.save(update_fields=("name",))
        return Response(APIKeyListView.serialize(api_key))

    def delete(self, request, key_id):
        """ Revoke an existing API key."""
        api_key = self.get_key(request, key_id)
        api_key.revoked = True
        api_key.save(update_fields=("revoked",))
        return Response(status=status.HTTP_204_NO_CONTENT)
