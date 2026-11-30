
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


# Get All Users
def get_users(request):

    users = User.objects.all()

    serializer = UserSerializer(users, many=True)

    return Response(
        serializer.data,
        status=status.HTTP_200_OK
    )


# Get User By ID
@api_view(['GET'])
def get_user_by_id(request, user_id):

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
