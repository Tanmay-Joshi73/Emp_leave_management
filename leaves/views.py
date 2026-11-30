
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone


# Temporary storage
leave_records = []
next_leave_id = 1


# POST /api/leaves/
@api_view(['POST'])
def create_leave(request):
    global next_leave_id

    required_fields = [
        'employee',
        'leave_type',
        'start_date',
        'end_date',
        'reason'
    ]

    missing_fields = [
        field for field in required_fields
        if not request.data.get(field)
    ]

    if missing_fields:
        return Response({
            "success": False,
            "errors": missing_fields
        }, status=status.HTTP_400_BAD_REQUEST)

    leave = {
        "id": next_leave_id,
        "employee": request.data['employee'],
        "leave_type": request.data['leave_type'],
        "start_date": request.data['start_date'],
        "end_date": request.data['end_date'],
        "reason": request.data['reason'],
        "status": "PENDING",
        "approved_by": None,
        "created_at": timezone.now().isoformat()
    }

    leave_records.append(leave)
    next_leave_id += 1

    return Response({
        "success": True,
        "message": "Leave created successfully",
        "data": leave
    }, status=status.HTTP_201_CREATED)


# GET /api/leaves/
@api_view(['GET'])
def get_leaves(request):
    return Response({
        "success": True,
        "count": len(leave_records),
        "data": leave_records
    })


# GET /api/leaves/{id}/
@api_view(['GET'])
def get_leave_by_id(request, leave_id):
    leave = next(
        (item for item in leave_records if item['id'] == leave_id),
        None
    )

    if leave is None:
        return Response({
            "success": False,
            "message": "Leave not found"
        }, status=status.HTTP_404_NOT_FOUND)

    return Response({
        "success": True,
        "data": leave
    })


# DELETE /api/leaves/{id}/
@api_view(['DELETE'])
def delete_leave(request, leave_id):
    leave = next(
        (item for item in leave_records if item['id'] == leave_id),
        None
    )

    if leave is None:
        return Response({
            "success": False,
            "message": "Leave not found"
        }, status=status.HTTP_404_NOT_FOUND)

    leave_records.remove(leave)

    return Response({
        "success": True,
        "message": "Leave deleted successfully"
    }, status=status.HTTP_200_OK)


# GET /api/leaves/pending/
@api_view(['GET'])
def get_pending_leaves(request):
    pending = [
        leave for leave in leave_records
        if leave['status'] == 'PENDING'
    ]

    return Response({
        "success": True,
        "count": len(pending),
        "data": pending
    })


# PATCH /api/leaves/{id}/approve/
@api_view(['PATCH'])
def approve_leave(request, leave_id):
    return update_leave_status(leave_id, 'APPROVED')


# PATCH /api/leaves/{id}/reject/
@api_view(['PATCH'])
def reject_leave(request, leave_id):
    return update_leave_status(leave_id, 'REJECTED')


def update_leave_status(leave_id, new_status):
    leave = next(
        (item for item in leave_records if item['id'] == leave_id),
        None
    )

    if leave is None:
        return Response({
            "success": False,
            "message": "Leave not found"
        }, status=status.HTTP_404_NOT_FOUND)

    if leave['status'] != 'PENDING':
        return Response({
            "success": False,
            "message": "Leave is already processed"
        }, status=status.HTTP_400_BAD_REQUEST)

    leave['status'] = new_status

    return Response({
        "success": True,
        "message": f"Leave {new_status.lower()} successfully",
        "data": leave
    })
