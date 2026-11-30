
from rest_framework import serializers
from .models import User


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, min_length=6)

    class Meta:
        model = User

        fields = [
            'id',
            'name',
            'email',
            'password',
            'role'
        ]

        read_only_fields = ['id']

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)

    def validate_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError(
                "A user with this email already exists."
            )

        return email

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
