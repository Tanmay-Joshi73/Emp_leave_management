from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.auth_views import generate_tokens
from accounts.models import User
from .models import Leave


class LeaveAPITests(APITestCase):

    def setUp(self):
        self.employee = User.objects.create_user(
            email='emp1@example.com',
            name='Employee One',
            password='Password123',
            role=User.Role.EMPLOYEE,
        )
        self.other_employee = User.objects.create_user(
            email='emp2@example.com',
            name='Employee Two',
            password='Password123',
            role=User.Role.EMPLOYEE,
        )
        self.manager = User.objects.create_user(
            email='mgr@example.com',
            name='Manager User',
            password='Password123',
            role=User.Role.MANAGER,
        )
        self.admin = User.objects.create_user(
            email='admin@example.com',
            name='Admin User',
            password='Password123',
            role=User.Role.ADMIN,
        )

        self.emp_token = generate_tokens(self.employee)['access']
        self.other_token = generate_tokens(self.other_employee)['access']
        self.mgr_token = generate_tokens(self.manager)['access']
        self.admin_token = generate_tokens(self.admin)['access']

        self.today = timezone.localdate()

    def test_requires_bearer_token(self):
        list_url = reverse('leaves-list-create')
        detail_url = reverse('leave-detail', kwargs={'leave_id': 1})

        self.assertEqual(self.client.get(list_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.post(list_url, {}, format='json').status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_leave_and_validations(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.emp_token}')
        url = reverse('leaves-list-create')

        # 1. start_date > end_date
        resp = self.client.post(url, {
            'leave_type': 'SICK',
            'start_date': (self.today + timedelta(days=5)).isoformat(),
            'end_date': (self.today + timedelta(days=3)).isoformat(),
            'reason': 'Invalid range',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('end_date', resp.data)

        # 2. start_date in the past
        resp = self.client.post(url, {
            'leave_type': 'SICK',
            'start_date': (self.today - timedelta(days=1)).isoformat(),
            'end_date': (self.today + timedelta(days=1)).isoformat(),
            'reason': 'Past date',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('start_date', resp.data)

        # 3. Valid leave creation (days 10..12)
        resp = self.client.post(url, {
            'leave_type': 'CASUAL',
            'start_date': (self.today + timedelta(days=10)).isoformat(),
            'end_date': (self.today + timedelta(days=12)).isoformat(),
            'reason': 'Family trip',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['employee'], self.employee.id)
        self.assertEqual(resp.data['total_days'], 3)

        # 4. Overlapping leave for same employee (days 11..15)
        resp = self.client.post(url, {
            'leave_type': 'SICK',
            'start_date': (self.today + timedelta(days=11)).isoformat(),
            'end_date': (self.today + timedelta(days=15)).isoformat(),
            'reason': 'Overlap test',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # 5. Same dates for a DIFFERENT employee should succeed
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.other_token}')
        resp = self.client.post(url, {
            'leave_type': 'SICK',
            'start_date': (self.today + timedelta(days=11)).isoformat(),
            'end_date': (self.today + timedelta(days=15)).isoformat(),
            'reason': 'Different employee',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['employee'], self.other_employee.id)

    def test_filtering_pagination_ordering_and_detail_delete(self):
        l1 = Leave.objects.create(
            employee=self.employee,
            leave_type=Leave.LeaveType.SICK,
            start_date=self.today + timedelta(days=1),
            end_date=self.today + timedelta(days=2),
            reason='Sick',
            status=Leave.Status.PENDING,
        )
        l2 = Leave.objects.create(
            employee=self.employee,
            leave_type=Leave.LeaveType.CASUAL,
            start_date=self.today + timedelta(days=5),
            end_date=self.today + timedelta(days=6),
            reason='Casual',
            status=Leave.Status.APPROVED,
        )
        l3 = Leave.objects.create(
            employee=self.other_employee,
            leave_type=Leave.LeaveType.SICK,
            start_date=self.today + timedelta(days=8),
            end_date=self.today + timedelta(days=9),
            reason='Other sick',
            status=Leave.Status.PENDING,
        )

        # Manager sees all and can filter by status, leave_type, employee, ordering, pagination
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.mgr_token}')
        list_url = reverse('leaves-list-create')

        resp = self.client.get(f'{list_url}?status=PENDING')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 2)

        resp = self.client.get(f'{list_url}?leave_type=SICK')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 2)

        resp = self.client.get(f'{list_url}?employee={self.employee.id}')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 2)

        resp = self.client.get(f'{list_url}?ordering=start_date&page=1&page_size=2')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 3)
        self.assertEqual(len(resp.data['results']), 2)
        self.assertIsNotNone(resp.data['next'])
        self.assertEqual(resp.data['results'][0]['id'], l1.id)
        self.assertEqual(resp.data['results'][1]['id'], l2.id)

        # ?ordering=-created_at and ?search=
        resp = self.client.get(f'{list_url}?ordering=-created_at')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['results'][0]['id'], l3.id)

        resp = self.client.get(f'{list_url}?search=Casual')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 1)
        self.assertEqual(resp.data['results'][0]['id'], l2.id)

        # Employee cannot view or delete another employee's leave
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.emp_token}')
        other_detail = reverse('leave-detail', kwargs={'leave_id': l3.id})
        self.assertEqual(self.client.get(other_detail).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(other_detail).status_code, status.HTTP_403_FORBIDDEN)

        # Employee can view and delete their own leave
        own_detail = reverse('leave-detail', kwargs={'leave_id': l1.id})
        self.assertEqual(self.client.get(own_detail).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(own_detail).status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Leave.objects.filter(id=l1.id).exists())

    def test_role_authorization_and_immutable_processed_leaves(self):
        emp_pending = Leave.objects.create(
            employee=self.employee,
            leave_type=Leave.LeaveType.CASUAL,
            start_date=self.today + timedelta(days=2),
            end_date=self.today + timedelta(days=3),
            reason='Personal',
            status=Leave.Status.PENDING,
        )
        emp_approved = Leave.objects.create(
            employee=self.employee,
            leave_type=Leave.LeaveType.SICK,
            start_date=self.today + timedelta(days=5),
            end_date=self.today + timedelta(days=6),
            reason='Flu',
            status=Leave.Status.APPROVED,
        )
        other_pending = Leave.objects.create(
            employee=self.other_employee,
            leave_type=Leave.LeaveType.PAID,
            start_date=self.today + timedelta(days=10),
            end_date=self.today + timedelta(days=11),
            reason='Vacation',
            status=Leave.Status.PENDING,
        )
        mgr_pending = Leave.objects.create(
            employee=self.manager,
            leave_type=Leave.LeaveType.CASUAL,
            start_date=self.today + timedelta(days=15),
            end_date=self.today + timedelta(days=16),
            reason='Manager leave',
            status=Leave.Status.PENDING,
        )

        # Employee sees only their own leaves (even if ?employee=other is passed)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.emp_token}')
        list_resp = self.client.get(f"{reverse('leaves-list-create')}?employee={self.other_employee.id}")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['count'], 0)

        own_list_resp = self.client.get(reverse('leaves-list-create'))
        self.assertEqual(own_list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(own_list_resp.data['count'], 2)

        # Employee cannot delete their own APPROVED leave
        approved_detail = reverse('leave-detail', kwargs={'leave_id': emp_approved.id})
        self.assertEqual(self.client.delete(approved_detail).status_code, status.HTTP_403_FORBIDDEN)

        # Employee cannot approve or reject leaves or view /api/leaves/pending/
        pending_url = reverse('pending-leaves')
        self.assertEqual(self.client.get(pending_url).status_code, status.HTTP_403_FORBIDDEN)
        approve_url = reverse('approve-leave', kwargs={'leave_id': other_pending.id})
        reject_url = reverse('reject-leave', kwargs={'leave_id': other_pending.id})
        self.assertEqual(self.client.patch(approve_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.patch(reject_url).status_code, status.HTTP_403_FORBIDDEN)

        # Manager sees only employee pending leaves on /api/leaves/pending/
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.mgr_token}')
        mgr_pending_resp = self.client.get(pending_url)
        self.assertEqual(mgr_pending_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(mgr_pending_resp.data['count'], 2)

        # Manager cannot approve or reject their own leave
        mgr_self_approve = reverse('approve-leave', kwargs={'leave_id': mgr_pending.id})
        mgr_self_reject = reverse('reject-leave', kwargs={'leave_id': mgr_pending.id})
        self.assertEqual(self.client.patch(mgr_self_approve).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.patch(mgr_self_reject).status_code, status.HTTP_403_FORBIDDEN)

        # Manager can approve an employee's PENDING leave
        emp_approve_url = reverse('approve-leave', kwargs={'leave_id': emp_pending.id})
        resp = self.client.patch(emp_approve_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['data']['status'], Leave.Status.APPROVED)
        self.assertEqual(resp.data['data']['approved_by'], self.manager.id)
        self.assertEqual(resp.data['data']['approved_by_name'], self.manager.name)

        # Once APPROVED, leave cannot be modified again (even by Manager or Admin)
        emp_reject_url = reverse('reject-leave', kwargs={'leave_id': emp_pending.id})
        self.assertEqual(self.client.patch(emp_reject_url).status_code, status.HTTP_400_BAD_REQUEST)

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.admin_token}')
        self.assertEqual(self.client.patch(emp_reject_url).status_code, status.HTTP_400_BAD_REQUEST)

        # Admin can reject another PENDING leave, and once REJECTED it cannot be modified again
        other_reject_url = reverse('reject-leave', kwargs={'leave_id': other_pending.id})
        self.assertEqual(self.client.patch(other_reject_url).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.patch(approve_url).status_code, status.HTTP_400_BAD_REQUEST)

        # Admin can access all leaves, see all pending leaves (including manager's), and delete any leave
        admin_pending_resp = self.client.get(pending_url)
        self.assertEqual(admin_pending_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_pending_resp.data['count'], 1)  # mgr_pending (others already processed)

        admin_list = self.client.get(reverse('leaves-list-create'))
        self.assertEqual(admin_list.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_list.data['count'], 4)
        self.assertEqual(
            self.client.delete(reverse('leave-detail', kwargs={'leave_id': mgr_pending.id})).status_code,
            status.HTTP_204_NO_CONTENT,
        )
