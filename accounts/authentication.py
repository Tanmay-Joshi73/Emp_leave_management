
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.exceptions import AuthenticationFailed


class CustomJWTAuthentication(JWTAuthentication):

    def get_raw_token(self, header):
        parts = header.split()
        if not parts:
            return None
        if parts[0].lower() != b"bearer":
            return None
        if len(parts) != 2:
            raise AuthenticationFailed(
                "Authorization header must contain two space-delimited values"
            )
        return parts[1]

    def authenticate(self, request):

        header = self.get_header(request)

        if header is None:
            return None

        raw_token = self.get_raw_token(header)

        if raw_token is None:
            return None

        # Validate JWT signature and expiration
        validated_token = self.get_validated_token(raw_token)

        # Retrieve user from JWT
        user = self.get_user(validated_token)

        # Verify token against database
        token_str = raw_token.decode("utf-8") if isinstance(raw_token, bytes) else raw_token

        if not user.access_token:
            raise AuthenticationFailed("No active access token")

        if user.access_token != token_str:
            raise AuthenticationFailed("Invalid or revoked token")

        return user, validated_token
