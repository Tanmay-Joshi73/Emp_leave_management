from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import User


class AuthJWTTests(APITestCase):

    def setUp(self):
        self.user_payload = {
            "name": "Jane Doe",
            "email": "Jane.Doe@example.com",
            "password": "StrongPassword123",
            "role": "EMPLOYEE",
        }

    def test_create_user_hashes_password_and_hides_it(self):
        response = self.client.post(
            reverse('users_collection'),
            self.user_payload,
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertNotIn('password', response.data)

        user = User.objects.get(email='jane.doe@example.com')
        self.assertTrue(user.check_password('StrongPassword123'))
        self.assertNotEqual(user.password, 'StrongPassword123')

    def test_login_me_refresh_and_logout_jwt_flow(self):
        # Create user via API
        create_resp = self.client.post(
            reverse('users_collection'),
            self.user_payload,
            format='json',
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)

        # Login even with a stale Authorization header
        self.client.credentials(HTTP_AUTHORIZATION='Bearer stale.invalid.token')
        login_resp = self.client.post(
            reverse('login'),
            {
                "email": "jane.doe@example.com",
                "password": "StrongPassword123",
            },
            format='json',
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        tokens = login_resp.data['tokens']
        access_1 = tokens['access']
        refresh_1 = tokens['refresh']

        # Access protected endpoint with valid token
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_1}')
        me_resp = self.client.get(reverse('current_user'))
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(me_resp.data['email'], 'jane.doe@example.com')

        # Refresh token rotates both access & refresh in DB
        refresh_resp = self.client.post(
            reverse('token_refresh'),
            {"refresh": refresh_1},
            format='json',
        )
        self.assertEqual(refresh_resp.status_code, status.HTTP_200_OK)
        access_2 = refresh_resp.data['tokens']['access']
        refresh_2 = refresh_resp.data['tokens']['refresh']
        self.assertNotEqual(access_1, access_2)

        # Old access token is now revoked
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_1}')
        old_me_resp = self.client.get(reverse('current_user'))
        self.assertEqual(old_me_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # Old refresh token cannot be reused
        reuse_resp = self.client.post(
            reverse('token_refresh'),
            {"refresh": refresh_1},
            format='json',
        )
        self.assertEqual(reuse_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # New access token works
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_2}')
        new_me_resp = self.client.get(reverse('current_user'))
        self.assertEqual(new_me_resp.status_code, status.HTTP_200_OK)

        # Logout revokes tokens
        logout_resp = self.client.post(reverse('logout'))
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)

        after_logout_me = self.client.get(reverse('current_user'))
        self.assertEqual(after_logout_me.status_code, status.HTTP_401_UNAUTHORIZED)

        after_logout_refresh = self.client.post(
            reverse('token_refresh'),
            {"refresh": refresh_2},
            format='json',
        )
        self.assertEqual(after_logout_refresh.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_register_endpoint_creates_user_and_returns_tokens(self):
        resp = self.client.post(
            reverse('register'),
            self.user_payload,
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertIn('access', resp.data['tokens'])
        self.assertIn('refresh', resp.data['tokens'])
        self.assertEqual(resp.data['user']['email'], 'jane.doe@example.com')
        self.assertNotIn('password', resp.data['user'])

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['tokens']['access']}")
        me_resp = self.client.get(reverse('current_user'))
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)

    def test_get_users_is_admin_only(self):
        from .auth_views import generate_tokens

        emp = User.objects.create_user(
            email='emp@example.com', name='Emp', password='Password123', role=User.Role.EMPLOYEE
        )
        mgr = User.objects.create_user(
            email='mgr@example.com', name='Mgr', password='Password123', role=User.Role.MANAGER
        )
        adm = User.objects.create_user(
            email='adm@example.com', name='Adm', password='Password123', role=User.Role.ADMIN
        )

        users_url = reverse('users_collection')

        # Unauthenticated -> 401
        self.assertEqual(self.client.get(users_url).status_code, status.HTTP_401_UNAUTHORIZED)

        # Employee & Manager -> 403
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {generate_tokens(emp)['access']}")
        self.assertEqual(self.client.get(users_url).status_code, status.HTTP_403_FORBIDDEN)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {generate_tokens(mgr)['access']}")
        self.assertEqual(self.client.get(users_url).status_code, status.HTTP_403_FORBIDDEN)

        # Admin -> 200
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {generate_tokens(adm)['access']}")
        resp = self.client.get(users_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 3)
