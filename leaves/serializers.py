from django.utils import timezone
from rest_framework import serializers

from .models import Leave


class LeaveSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.name', read_only=True)
    employee_email = serializers.EmailField(source='employee.email', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.name', read_only=True, default=None)
    total_days = serializers.IntegerField(read_only=True)

    class Meta:
        model = Leave
        fields = [
            'id',
            'employee',
            'employee_name',
            'employee_email',
            'leave_type',
            'start_date',
            'end_date',
            'reason',
            'status',
            'approved_by',
            'approved_by_name',
            'total_days',
            'created_at',
        ]
        read_only_fields = ['id', 'employee', 'status', 'approved_by', 'created_at']

    def validate(self, attrs):
        start_date = attrs.get('start_date')
        end_date = attrs.get('end_date')

        if start_date and end_date and start_date > end_date:
            raise serializers.ValidationError({
                'end_date': 'end_date must be greater than or equal to start_date.'
            })

        if start_date and start_date < timezone.localdate():
            raise serializers.ValidationError({
                'start_date': 'start_date cannot be in the past.'
            })

        request = self.context.get('request')
        employee = request.user if request else getattr(self.instance, 'employee', None)

        if employee and start_date and end_date:
            overlapping = Leave.objects.filter(
                employee=employee,
                start_date__lte=end_date,
                end_date__gte=start_date,
            ).exclude(status=Leave.Status.REJECTED)

            if self.instance is not None:
                overlapping = overlapping.exclude(pk=self.instance.pk)

            if overlapping.exists():
                raise serializers.ValidationError(
                    'Overlapping leave request exists for this employee in the selected date range.'
                )

        return attrs

