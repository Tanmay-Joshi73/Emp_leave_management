
from rest_framework import serializers
from .models import User


class UserSerializer(serializers.ModelSerializer):

    class Meta:
        model = User

        fields = [
            'id',
            'name',
            'email',
            'role'
        ]

        read_only_fields = ['id']

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError(
                "A user with this email already exists."
            )

        return value.lower()

    def validate_name(self, value):
        if not value.strip():
            raise serializers.ValidationError(
                "Name cannot be empty."
            )

        return value.strip()

    def validate_role(self, value):
        if value not in User.Role.values:
            raise serializers.ValidationError(
                "Invalid role. Choose EMPLOYEE, MANAGER, or ADMIN."
            )

        return value
