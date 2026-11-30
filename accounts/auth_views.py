
from datetime import datetime, timezone

from django.contrib.auth import authenticate

from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User
from .serilization import UserSerializer


def generate_tokens(user):

    # Generate refresh token
    refresh = RefreshToken.for_user(user)

    # Add user role to the signed token
    refresh['role'] = user.role

    # Generate access token
    access = refresh.access_token

    # Calculate access token expiry
    expiry = datetime.fromtimestamp(
        access['exp'],
        tz=timezone.utc
    )

    # Store tokens in the User table
    user.access_token = str(access)
    user.refresh_token = str(refresh)
    user.token_expiry = expiry

    user.save(update_fields=[
        'access_token',
        'refresh_token',
        'token_expiry'
    ])

    return {
        'access': str(access),
        'refresh': str(refresh),
        'expires_at': expiry.isoformat()
    }


# Register API
@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def register_user(request):

    serializer = UserSerializer(data=request.data)

    if serializer.is_valid():
        user = serializer.save()
        tokens = generate_tokens(user)

        return Response(
            {
                "message": "Registration successful",
                "user": serializer.data,
                "tokens": tokens
            },
            status=status.HTTP_201_CREATED
        )

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )


# Login API
@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def login_user(request):

    email = request.data.get('email')
    password = request.data.get('password')

    if not email or not password:
        return Response(
            {"error": "Email and password are required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Authenticate user credentials
    user = authenticate(
        request,
        email=email.strip().lower(),
        password=password
    )

    if user is None:
        return Response(
            {"error": "Invalid email or password"},
            status=status.HTTP_401_UNAUTHORIZED
        )

    # Generate and store JWT tokens
    tokens = generate_tokens(user)

    return Response(
        {
            "message": "Login successful",
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "role": user.role
            },
            "tokens": tokens
        },
        status=status.HTTP_200_OK
    )


# Refresh Token API
@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def refresh_token_view(request):

    raw_refresh = request.data.get('refresh')

    if not raw_refresh:
        return Response(
            {"error": "Refresh token is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        token = RefreshToken(raw_refresh)
        user = User.objects.get(id=token['user_id'])
    except (TokenError, User.DoesNotExist, KeyError):
        return Response(
            {"error": "Invalid or expired refresh token"},
            status=status.HTTP_401_UNAUTHORIZED
        )

    if not user.is_active or user.refresh_token != raw_refresh:
        return Response(
            {"error": "Invalid or revoked refresh token"},
            status=status.HTTP_401_UNAUTHORIZED
        )

    tokens = generate_tokens(user)

    return Response(
        {
            "message": "Token refreshed successfully",
            "tokens": tokens
        },
        status=status.HTTP_200_OK
    )


# Logout API
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_user(request):

    user = request.user
    user.access_token = None
    user.refresh_token = None
    user.token_expiry = None
    user.save(update_fields=['access_token', 'refresh_token', 'token_expiry'])

    return Response(
        {"message": "Logout successful"},
        status=status.HTTP_200_OK
    )


# Current Authenticated User API
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def current_user(request):

    serializer = UserSerializer(request.user)

    return Response(
        serializer.data,
        status=status.HTTP_200_OK
    )
