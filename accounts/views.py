
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .models import User
from .serilization import UserSerializer


# Create User
def create_user(request):

    serializer = UserSerializer(data=request.data)

    if serializer.is_valid():

        serializer.save()

        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED
        )

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )


# Get All Users (Admin only)
def get_users(request):

    if not request.user or not request.user.is_authenticated:
        return Response(
            {"detail": "Authentication credentials were not provided."},
            status=status.HTTP_401_UNAUTHORIZED
        )

    if not (request.user.is_superuser or request.user.is_staff or request.user.role == User.Role.ADMIN):
        return Response(
            {"detail": "Only admins can view all users."},
            status=status.HTTP_403_FORBIDDEN
        )

    users = User.objects.all()

    serializer = UserSerializer(users, many=True)

    return Response(
        serializer.data,
        status=status.HTTP_200_OK
    )


# Get User By ID (Admin or own profile)
@api_view(['GET'])
def get_user_by_id(request, user_id):

    if not request.user or not request.user.is_authenticated:
        return Response(
            {"detail": "Authentication credentials were not provided."},
            status=status.HTTP_401_UNAUTHORIZED
        )

    is_admin = request.user.is_superuser or request.user.is_staff or request.user.role == User.Role.ADMIN
    if not is_admin and request.user.id != user_id:
        return Response(
            {"detail": "You do not have permission to view this user."},
            status=status.HTTP_403_FORBIDDEN
        )

    try:
        user = User.objects.get(id=user_id)

    except User.DoesNotExist:

        return Response(
            {"error": "User not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    serializer = UserSerializer(user)

    return Response(
        serializer.data,
        status=status.HTTP_200_OK
    )


# User Collection Dispatcher
@api_view(['GET', 'POST'])
def users_collection(request):

    if request.method == 'POST':
        return create_user(request)

    elif request.method == 'GET':
        return get_users(request)
