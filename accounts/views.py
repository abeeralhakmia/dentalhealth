from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.pagination import PageNumberPagination
from django.db.models import Avg
from .models import User, PatientProfile, StudentProfile, DoctorProfile, FriendRequest, Notification, Case, Group, TreatmentSession
from .serializers import (
    RegisterSerializer, LoginSerializer, LogoutSerializer,
    PatientProfileSerializer, StudentProfileSerializer, DoctorProfileSerializer,
    FriendRequestSerializer, FriendRequestActionSerializer, NotificationSerializer,
    CaseSerializer, CaseStatusUpdateSerializer, CaseAcceptSerializer, GroupSerializer, TreatmentSessionSerializer,UserSerializer,LimitedStudentSerializer
)
from .serializers_jwt import CustomTokenObtainPairSerializer
import logging
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
logger = logging.getLogger(__name__)

def format_errors(errors):
    """Helper function to format errors into a list with field-specific messages for missing fields."""
    error_list = []
    if isinstance(errors, dict):
        for field, messages in errors.items():
            if field.lower() == 'non_field_errors':
                if isinstance(messages, list):
                    for message in messages:
                        error_list.append(str(message))
                else:
                    error_list.append(str(messages))
            else:
                if isinstance(messages, list):
                    for message in messages:
                        if str(message) == "This field is required.":
                            error_list.append(f"The {field} field is required.")
                        else:
                            error_list.append(f"{field.capitalize()}: {message}")
                else:
                    if str(messages) == "This field is required.":
                        error_list.append(f"The {field} field is required.")
                    else:
                        error_list.append(f"{field.capitalize()}: {messages}")
    elif isinstance(errors, list):
        error_list = [str(error) for error in errors]
    else:
        error_list = [str(errors)]
    return error_list

class StandardResultsSetPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100

# class CaseCreateView(APIView):
#     permission_classes = [IsAuthenticated]

#     def post(self, request):
#         if request.user.user_type != 'patient':
#             return Response({"errors": ["Only patients can create cases."]}, status=status.HTTP_403_FORBIDDEN)

#         logger.debug("Request POST data: %s", dict(request.POST))
#         logger.debug("Request FILES data: %s", dict(request.FILES))
#         serializer = CaseSerializer(data=request.data)
#         if serializer.is_valid():
#             serializer.save(patient=request.user)
#             return Response(serializer.data, status=status.HTTP_201_CREATED)
#         return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)
class FriendRequestCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        logger.debug(f"Processing PATCH request to cancel friend request {pk} by user {request.user.email}")
        try:
            friend_request = FriendRequest.objects.get(id=pk, from_user=request.user, status='pending')
        except FriendRequest.DoesNotExist:
            logger.error(f"Friend request {pk} not found, not pending, or user {request.user.email} is not the sender")
            return Response({"errors": ["Friend request not found, not pending, or you are not the sender."]}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            friend_request.status = 'cancelled'
            friend_request.save()
            logger.debug(f"After save: Friend request {pk} status={friend_request.status}")
            content_type = ContentType.objects.get_for_model(FriendRequest)
            Notification.objects.create(
                recipient=friend_request.to_user,
                message=f"The friend request from {friend_request.from_user.email} was cancelled.",
                content_type=content_type,
                object_id=friend_request.id,
                notification_type='friend_request_cancelled'
            )
            friend_request.refresh_from_db()
            logger.debug(f"After refresh: Friend request {pk} status={friend_request.status}")
        return Response(FriendRequestSerializer(friend_request).data, status=status.HTTP_200_OK)

class FriendRemoveView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, friend_id):
        logger.debug(f"Processing DELETE request to remove friend {friend_id} by user {request.user.email}")
        try:
            friend = User.objects.get(id=friend_id)
        except User.DoesNotExist:
            logger.error(f"User {friend_id} not found")
            return Response({"errors": ["User not found."]}, status=status.HTTP_404_NOT_FOUND)

        if friend not in request.user.friends.all():
            logger.error(f"User {friend.email} is not a friend of {request.user.email}")
            return Response({"errors": ["This user is not your friend."]}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            request.user.friends.remove(friend)
            friend.friends.remove(request.user)
            logger.debug(f"Removed friend relationship between {request.user.email} and {friend.email}")
            content_type = ContentType.objects.get_for_model(User)
            Notification.objects.create(
                recipient=friend,
                message=f"{request.user.email} has removed you as a friend.",
                content_type=content_type,
                object_id=request.user.id,
                notification_type='friend_removed'
            )
        return Response({"message": f"Friend relationship with {friend.email} removed successfully."}, status=status.HTTP_200_OK)
class PatientCaseListView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get(self, request):
        if request.user.user_type != 'patient':
            return Response({"errors": ["Only patients can view their cases."]}, status=status.HTTP_403_FORBIDDEN)

        filter_by = request.query_params.get('filter_by', 'all')
        valid_filters = ['all', 'pending', 'active', 'completed', 'rejected']
        if filter_by not in valid_filters:
            return Response({"errors": ["Invalid filter_by value. Must be one of: all, pending, active, completed, rejected."]},
                           status=status.HTTP_400_BAD_REQUEST)

        cases = Case.objects.filter(patient=request.user)
        if filter_by != 'all':
            cases = cases.filter(status=filter_by)

        paginator = self.pagination_class()
        result_page = paginator.paginate_queryset(cases, request)
        serializer = CaseSerializer(result_page, many=True)
        return paginator.get_paginated_response(serializer.data)

class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer

class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        logger.debug(f"Processing registration for email: {request.data.get('email')}")
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            with transaction.atomic():
                user = serializer.create(serializer.validated_data)
                refresh = RefreshToken.for_user(user)
                content_type = ContentType.objects.get_for_model(User)
                Notification.objects.create(
                    recipient=user,
                    message=f"Welcome to DentalHealth,Please Complete Your Profile, {user.first_name}!",
                    content_type=content_type,
                    object_id=user.id,
                    notification_type='welcome'
                )
                logger.debug(f"User {user.email} registered and welcome notification created")
            return Response({
                'user': {
                    'id': user.id,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'user_type': user.user_type
                },
                'refresh': str(refresh),
                'access': str(refresh.access_token)
            }, status=status.HTTP_201_CREATED)
        logger.error(f"Registration failed: {serializer.errors}")
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)

class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data['user']
            refresh = RefreshToken.for_user(user)
            return Response({
                'user': {
                    'id': user.id,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'user_type': user.user_type
                },
                'refresh': str(refresh),
                'access': str(refresh.access_token)
            }, status=status.HTTP_200_OK)
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)

class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        if serializer.is_valid():
            try:
                refresh_token = serializer.validated_data['refresh']
                token = RefreshToken(refresh_token)
                token.blacklist()
                return Response({"message": "Successfully logged out."}, status=status.HTTP_205_RESET_CONTENT)
            except Exception as e:
                return Response({"errors": ["Failed to blacklist refresh token: " + str(e)]}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)

class DeleteAccountView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request):
        user = request.user
        try:
            if user.user_type == 'patient':
                PatientProfile.objects.filter(user=user).delete()
            elif user.user_type == 'student':
                StudentProfile.objects.filter(user=user).delete()
            elif user.user_type == 'doctor':
                DoctorProfile.objects.filter(user=user).delete()
            else:
                return Response({"errors": ["User type is invalid or not supported."]}, status=status.HTTP_400_BAD_REQUEST)
            user.delete()
            return Response({"message": "Account successfully deleted."}, status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response({"errors": ["Failed to delete account: " + str(e)]}, status=status.HTTP_400_BAD_REQUEST)

class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if user.user_type == 'patient':
            try:
                profile = PatientProfile.objects.get(user=user)
                serializer = PatientProfileSerializer(profile)
            except PatientProfile.DoesNotExist:
                return Response({"errors": ["Patient profile not found for this user."]}, status=status.HTTP_404_NOT_FOUND)
        elif user.user_type == 'student':
            try:
                profile = StudentProfile.objects.get(user=user)
                serializer = StudentProfileSerializer(profile)
            except StudentProfile.DoesNotExist:
                return Response({"errors": ["Student profile not found for this user."]}, status=status.HTTP_404_NOT_FOUND)
        elif user.user_type == 'doctor':
            try:
                profile = DoctorProfile.objects.get(user=user)
                serializer = DoctorProfileSerializer(profile)
            except DoctorProfile.DoesNotExist:
                return Response({"errors": ["Doctor profile not found for this user."]}, status=status.HTTP_404_NOT_FOUND)
        else:
            return Response({"errors": ["User type is invalid or not supported."]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.data)

    def put(self, request):
        user = request.user
        if user.user_type == 'patient':
            try:
                profile = PatientProfile.objects.get(user=user)
                serializer = PatientProfileSerializer(profile, data=request.data, partial=True)
            except PatientProfile.DoesNotExist:
                return Response({"errors": ["Patient profile not found for this user."]}, status=status.HTTP_404_NOT_FOUND)
        elif user.user_type == 'student':
            try:
                profile = StudentProfile.objects.get(user=user)
                serializer = StudentProfileSerializer(profile, data=request.data, partial=True)
            except StudentProfile.DoesNotExist:
                return Response({"errors": ["Student profile not found for this user."]}, status=status.HTTP_404_NOT_FOUND)
        elif user.user_type == 'doctor':
            try:
                profile = DoctorProfile.objects.get(user=user)
                serializer = DoctorProfileSerializer(profile, data=request.data, partial=True)
            except DoctorProfile.DoesNotExist:
                return Response({"errors": ["Doctor profile not found for this user."]}, status=status.HTTP_404_NOT_FOUND)
        else:
            return Response({"errors": ["User type is invalid or not supported."]}, status=status.HTTP_400_BAD_REQUEST)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)

class StandardResultsSetPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100

class FriendRequestListView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get(self, request):
        filter_by = request.query_params.get('filter_by', 'all')
        valid_filters = ['all', 'sent', 'received', 'pending', 'accepted', 'rejected']
        if filter_by not in valid_filters:
            return Response({"errors": ["Invalid filter_by value. Must be one of: all, sent, received, pending, accepted, rejected."]},
                           status=status.HTTP_400_BAD_REQUEST)

        if filter_by == 'sent':
            friend_requests = FriendRequest.objects.filter(from_user=request.user)
        elif filter_by == 'received':
            friend_requests = FriendRequest.objects.filter(to_user=request.user)
        elif filter_by in ['pending', 'accepted', 'rejected']:
            friend_requests = FriendRequest.objects.filter(
                from_user=request.user
            ) | FriendRequest.objects.filter(to_user=request.user)
            friend_requests = friend_requests.filter(status=filter_by)
        else:  # 'all'
            friend_requests = FriendRequest.objects.filter(
                from_user=request.user
            ) | FriendRequest.objects.filter(to_user=request.user)

        friend_requests = friend_requests.order_by('-created_at')
        paginator = self.pagination_class()
        result_page = paginator.paginate_queryset(friend_requests, request)
        serializer = FriendRequestSerializer(result_page, many=True)
        logger.debug(f"Returning {len(result_page)} friend requests for user {request.user.email}")
        return paginator.get_paginated_response(serializer.data)

class FriendRequestCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = FriendRequestSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            friend_request = serializer.save()
            logger.debug(f"Friend request created: {friend_request}")
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        logger.error(f"Friend request creation failed: {serializer.errors}")
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)


class FriendRequestActionView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        logger.debug(f"Processing PATCH request for friend request {pk} by user {request.user.email}")
        try:
            friend_request = FriendRequest.objects.get(id=pk, to_user=request.user)
        except FriendRequest.DoesNotExist:
            logger.error(f"Friend request {pk} not found or user {request.user.email} is not the recipient")
            return Response({"errors": ["Friend request not found or you are not the recipient."]}, status=status.HTTP_404_NOT_FOUND)

        serializer = FriendRequestActionSerializer(friend_request, data=request.data, context={'request': request})
        if serializer.is_valid():
            action = serializer.validated_data['action']
            logger.debug(f"Validated action: {action} for friend request {pk}")
            with transaction.atomic():  # Ensure database consistency
                if action == 'accept':
                    if friend_request.status != 'pending':
                        logger.error(f"Friend request {pk} is not pending, current status: {friend_request.status}")
                        return Response({"errors": ["Only pending friend requests can be accepted."]}, status=status.HTTP_400_BAD_REQUEST)
                    friend_request.status = 'accepted'
                    # Prevent duplicate friendships
                    if friend_request.to_user not in friend_request.from_user.friends.all():
                        logger.debug(f"Adding {friend_request.to_user.email} to {friend_request.from_user.email}'s friends")
                        friend_request.from_user.friends.add(friend_request.to_user)
                    if friend_request.from_user not in friend_request.to_user.friends.all():
                        logger.debug(f"Adding {friend_request.from_user.email} to {friend_request.to_user.email}'s friends")
                        friend_request.to_user.friends.add(friend_request.from_user)
                    friend_request.save()
                    logger.debug(f"After save: Friend request {pk} status={friend_request.status}")
                    content_type = ContentType.objects.get_for_model(FriendRequest)
                    Notification.objects.create(
                        recipient=friend_request.from_user,
                        message=f"Your friend request to {friend_request.to_user.email} was accepted.",
                        content_type=content_type,
                        object_id=friend_request.id,
                        notification_type='friend_request_accepted'
                    )
                elif action == 'reject':
                    friend_request.status = 'rejected'
                    friend_request.save()
                    logger.debug(f"After save: Friend request {pk} status={friend_request.status}")
                    content_type = ContentType.objects.get_for_model(FriendRequest)
                    Notification.objects.create(
                        recipient=friend_request.from_user,
                        message=f"Your friend request to {friend_request.to_user.email} was rejected.",
                        content_type=content_type,
                        object_id=friend_request.id,
                        notification_type='friend_request_rejected'
                    )
                friend_request.refresh_from_db()  # Ensure latest DB state
                logger.debug(f"After refresh: Friend request {pk} status={friend_request.status}")
                return Response(FriendRequestSerializer(friend_request).data, status=status.HTTP_200_OK)
        logger.error(f"Friend request action failed: {serializer.errors}")
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)
#===============================================================================
class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        notifications = Notification.objects.filter(recipient=request.user).order_by('-created_at')
        logger.debug(f"Retrieving notifications for {request.user.email}: {notifications.count()} found")
        serializer = NotificationSerializer(notifications, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class NotificationMarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, notification_id):
        try:
            notification = Notification.objects.get(id=notification_id, recipient=request.user)
        except Notification.DoesNotExist:
            logger.error(f"Notification {notification_id} not found for user {request.user.email}")
            return Response({"errors": ["Notification not found."]}, status=status.HTTP_404_NOT_FOUND)

        notification.is_read = True
        notification.save()
        logger.debug(f"Notification {notification_id} marked as read for {request.user.email}")
        return Response(NotificationSerializer(notification).data, status=status.HTTP_200_OK)

class NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        notifications = Notification.objects.filter(recipient=request.user, is_read=False)
        count = notifications.count()
        notifications.update(is_read=True)
        logger.debug(f"Marked {count} notifications as read for {request.user.email}")
        return Response({"message": f"Marked {count} notifications as read"}, status=status.HTTP_200_OK)

class CaseCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.user_type != 'patient':
            logger.error(f"User {request.user.email} is not a patient")
            return Response({"errors": ["Only patients can create cases."]}, status=status.HTTP_403_FORBIDDEN)
        logger.debug("Request POST data: %s", dict(request.POST))
        logger.debug("Request FILES data: %s", dict(request.FILES))
        serializer = CaseSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            case = serializer.save(patient=request.user)
            logger.debug(f"Case {case.id} created by {request.user.email}")
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        logger.error(f"Case creation failed: {serializer.errors}")
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)



class DoctorCaseListView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get(self, request):
        if request.user.user_type != 'doctor':
            return Response({"errors": ["Only doctors can view all cases."]}, status=status.HTTP_403_FORBIDDEN)
        filter_by = request.query_params.get('filter_by', 'all')
        valid_filters = ['all', 'pending', 'active', 'completed', 'rejected']
        if filter_by not in valid_filters:
            return Response({"errors": ["Invalid filter_by value. Must be one of: all, pending, active, completed, rejected."]},
                           status=status.HTTP_400_BAD_REQUEST)
        logger.debug("Fetching cases with filter_by: %s", filter_by)
        cases = Case.objects.all()
        if filter_by != 'all':
            cases = cases.filter(status=filter_by)
        paginator = self.pagination_class()
        result_page = paginator.paginate_queryset(cases, request)
        serializer = CaseSerializer(result_page, many=True)
        logger.debug("Returning %d cases", len(result_page))
        return paginator.get_paginated_response(serializer.data)

class CaseStatusUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, case_id):
        if request.user.user_type != 'doctor':
            logger.error(f"User {request.user.email} is not a doctor")
            return Response({"errors": ["Only doctors can update case status."]}, status=status.HTTP_403_FORBIDDEN)
        try:
            case = Case.objects.get(id=case_id)
        except Case.DoesNotExist:
            logger.error(f"Case {case_id} not found")
            return Response({"errors": ["Case not found."]}, status=status.HTTP_404_NOT_FOUND)
        serializer = CaseStatusUpdateSerializer(case, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            logger.debug(f"Case {case_id} status updated to {case.status}")
            return Response(serializer.data, status=status.HTTP_200_OK)
        logger.error(f"Case status update failed: {serializer.errors}")
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)

class CaseAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, case_id):
        if request.user.user_type != 'doctor':
            logger.error(f"User {request.user.email} is not a doctor")
            return Response({"errors": ["Only doctors can accept cases."]}, status=status.HTTP_403_FORBIDDEN)
        try:
            case = Case.objects.get(id=case_id)
        except Case.DoesNotExist:
            logger.error(f"Case {case_id} not found")
            return Response({"errors": ["Case not found."]}, status=status.HTTP_404_NOT_FOUND)
        if case.status != 'pending':
            return Response({"errors": ["Only pending cases can be accepted."]}, status=status.HTTP_400_BAD_REQUEST)
        serializer = CaseAcceptSerializer(case, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            group = serializer.validated_data['group']
            case.status = 'active'
            case.group = group
            case.save()
            group.current_case_number += 1
            if group.current_case_number >= group.max_case_number:
                group.status = 'full'
            group.save()
            logger.debug(f"Case {case_id} accepted and assigned to group {group.name} by user {request.user.email}")
            return Response(CaseSerializer(case).data, status=status.HTTP_200_OK)
        logger.error(f"Case acceptance failed: {serializer.errors}")
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)

class GroupCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.user_type != 'doctor':
            logger.error(f"User {request.user.email} is not a doctor")
            return Response({"errors": ["Only doctors can create groups."]}, status=status.HTTP_403_FORBIDDEN)
        logger.debug("Request POST data: %s", dict(request.POST))
        serializer = GroupSerializer(data=request.data)
        if serializer.is_valid():
            group = serializer.save()
            logger.debug(f"Created group: {group}")
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        logger.error(f"Group creation failed: {serializer.errors}")
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)

class GroupEditView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, group_id):
        if request.user.user_type not in ['doctor', 'student']:
            logger.error(f"User {request.user.email} is not a doctor or student")
            return Response({"errors": ["Only doctors and students can view group details."]}, status=status.HTTP_403_FORBIDDEN)
        try:
            group = Group.objects.prefetch_related('students').get(id=group_id)
        except Group.DoesNotExist:
            logger.error(f"Group {group_id} not found")
            return Response({"errors": ["Group not found."]}, status=status.HTTP_404_NOT_FOUND)
        serializer = GroupSerializer(group)
        logger.debug(f"Returning group details for ID: {group_id}")
        return Response(serializer.data)

    def patch(self, request, group_id):
        if request.user.user_type != 'doctor':
            logger.error(f"User {request.user.email} is not a doctor")
            return Response({"errors": ["Only doctors can edit groups."]}, status=status.HTTP_403_FORBIDDEN)
        try:
            group = Group.objects.get(id=group_id)
        except Group.DoesNotExist:
            logger.error(f"Group {group_id} not found")
            return Response({"errors": ["Group not found."]}, status=status.HTTP_404_NOT_FOUND)
        serializer = GroupSerializer(group, data=request.data, partial=True)
        if serializer.is_valid():
            group = serializer.save()
            logger.debug(f"Updated group: {group}")
            return Response(serializer.data)
        logger.error(f"Group update failed: {serializer.errors}")
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)

class GroupDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, group_id):
        if request.user.user_type != 'doctor':
            logger.error(f"User {request.user.email} is not a doctor")
            return Response({"errors": ["Only doctors can delete groups."]}, status=status.HTTP_403_FORBIDDEN)
        try:
            group = Group.objects.get(id=group_id)
        except Group.DoesNotExist:
            logger.error(f"Group {group_id} not found")
            return Response({"errors": ["Group not found."]}, status=status.HTTP_404_NOT_FOUND)
        if group.cases.exists():
            return Response({"errors": ["Cannot delete group with assigned cases."]}, status=status.HTTP_400_BAD_REQUEST)
        group_name = group.name
        group.delete()
        logger.debug(f"Deleted group ID: {group_id}, Name: {group_name} by user: {request.user.email}")
        return Response({"message": "Group successfully deleted."}, status=status.HTTP_200_OK)

class GroupListView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = PageNumberPagination

    def get(self, request):
        if request.user.user_type not in ['doctor', 'student']:
            logger.error(f"User {request.user.email} is not a doctor or student")
            return Response({"errors": ["Only doctors and students can view groups."]}, status=status.HTTP_403_FORBIDDEN)
        filter_by = request.query_params.get('filter_by', 'all')
        valid_filters = ['all', 'active', 'full', 'deactivated']
        if filter_by not in valid_filters:
            return Response({"errors": ["Invalid filter_by value. Must be one of: all, active, full, deactivated."]},
                           status=status.HTTP_400_BAD_REQUEST)
        groups = Group.objects.all()
        if filter_by != 'all':
            groups = groups.filter(status=filter_by)
        paginator = self.pagination_class()
        result_page = paginator.paginate_queryset(groups, request)
        if result_page is not None:
            serializer = GroupSerializer(result_page, many=True)
            logger.debug(f"Returning {len(result_page)} groups")
            return paginator.get_paginated_response(serializer.data)
        else:
            serializer = GroupSerializer(groups, many=True)
            logger.debug(f"Returning {groups.count()} groups (no pagination)")
            return Response(serializer.data)

class GroupCaseListView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get(self, request, group_id):
        if request.user.user_type not in ['doctor', 'student']:
            logger.error(f"User {request.user.email} is not a doctor or student")
            return Response({"errors": ["Only doctors and students can view group cases."]}, status=status.HTTP_403_FORBIDDEN)
        try:
            group = Group.objects.prefetch_related('cases').get(id=group_id)
        except Group.DoesNotExist:
            logger.error(f"Group {group_id} not found")
            return Response({"errors": ["Group not found."]}, status=status.HTTP_404_NOT_FOUND)
        if request.user.user_type == 'student' and not group.students.filter(id=request.user.id).exists():
            logger.error(f"User {request.user.email} is not a member of group {group_id}")
            return Response({"errors": ["You are not a member of this group."]}, status=status.HTTP_403_FORBIDDEN)
        filter_by = request.query_params.get('filter_by', 'all')
        valid_filters = ['all', 'pending', 'active', 'completed', 'rejected']
        if filter_by not in valid_filters:
            return Response({"errors": ["Invalid filter_by value. Must be one of: all, pending, active, completed, rejected."]},
                           status=status.HTTP_400_BAD_REQUEST)
        cases = group.cases.all()
        if filter_by != 'all':
            cases = cases.filter(status=filter_by)
        paginator = self.pagination_class()
        result_page = paginator.paginate_queryset(cases, request)
        serializer = CaseSerializer(result_page, many=True)
        logger.debug(f"Returning {len(result_page)} cases for group ID: {group_id}")
        return paginator.get_paginated_response(serializer.data)

class TreatmentSessionCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.user_type != 'doctor':
            logger.error(f"User {request.user.email} is not a doctor")
            return Response({"errors": ["Only doctors can create treatment sessions."]}, status=status.HTTP_403_FORBIDDEN)
        serializer = TreatmentSessionSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            session = serializer.save()
            logger.debug(f"Created treatment session {session.id} for case {session.case.id} by user {request.user.email}")
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        logger.error(f"Treatment session creation failed: {serializer.errors}")
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)

class TreatmentSessionUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, session_id):
        try:
            session = TreatmentSession.objects.get(id=session_id)
        except TreatmentSession.DoesNotExist:
            logger.error(f"Treatment session {session_id} not found")
            return Response({"errors": ["Treatment session not found."]}, status=status.HTTP_404_NOT_FOUND)
        if request.user.user_type == 'student' and not session.group.students.filter(id=request.user.id).exists():
            logger.error(f"User {request.user.email} is not a member of the group assigned to session {session_id}")
            return Response({"errors": ["You are not a member of the group assigned to this session."]}, status=status.HTTP_403_FORBIDDEN)
        if request.user.user_type not in ['doctor', 'student']:
            logger.error(f"User {request.user.email} is not a doctor or student")
            return Response({"errors": ["Only doctors and students can update treatment sessions."]}, status=status.HTTP_403_FORBIDDEN)
        serializer = TreatmentSessionSerializer(session, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            session = serializer.save()
            logger.debug(f"Updated treatment session {session.id} by user {request.user.email}")
            return Response(serializer.data, status=status.HTTP_200_OK)
        logger.error(f"Treatment session update failed: {serializer.errors}")
        return Response({"errors": format_errors(serializer.errors)}, status=status.HTTP_400_BAD_REQUEST)

class TreatmentSessionListView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get(self, request, case_id):
        try:
            case = Case.objects.get(id=case_id)
        except Case.DoesNotExist:
            logger.error(f"Case {case_id} not found")
            return Response({"errors": ["Case not found."]}, status=status.HTTP_404_NOT_FOUND)
        if request.user.user_type == 'student' and (not case.group or not case.group.students.filter(id=request.user.id).exists()):
            logger.error(f"User {request.user.email} is not a member of the group assigned to case {case_id}")
            return Response({"errors": ["You are not a member of the group assigned to this case."]}, status=status.HTTP_403_FORBIDDEN)
        if request.user.user_type == 'patient' and case.patient != request.user:
            logger.error(f"User {request.user.email} is not the patient for case {case_id}")
            return Response({"errors": ["You can only view treatment sessions for your own cases."]}, status=status.HTTP_403_FORBIDDEN)
        if request.user.user_type not in ['doctor', 'student', 'patient']:
            logger.error(f"User {request.user.email} is not a doctor, student, or patient")
            return Response({"errors": ["Only doctors, students, and patients can view treatment sessions."]}, status=status.HTTP_403_FORBIDDEN)
        filter_by = request.query_params.get('filter_by', 'all')
        valid_filters = ['all', 'pending', 'done', 'evaluated', 'skipped']
        if filter_by not in valid_filters:
            return Response({"errors": ["Invalid filter_by value. Must be one of: all, pending, done, evaluated, skipped."]},
                           status=status.HTTP_400_BAD_REQUEST)
        sessions = TreatmentSession.objects.filter(case=case)
        if filter_by != 'all':
            sessions = sessions.filter(status=filter_by)
        paginator = self.pagination_class()
        result_page = paginator.paginate_queryset(sessions, request)
        serializer = TreatmentSessionSerializer(result_page, many=True)
        logger.debug(f"Returning {len(result_page)} treatment sessions for case ID: {case_id}")
        return paginator.get_paginated_response(serializer.data)

class TreatmentSessionDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, session_id):
        if request.user.user_type != 'doctor':
            logger.error(f"User {request.user.email} is not a doctor")
            return Response({"errors": ["Only doctors can delete treatment sessions."]}, status=status.HTTP_403_FORBIDDEN)
        try:
            session = TreatmentSession.objects.get(id=session_id)
        except TreatmentSession.DoesNotExist:
            logger.error(f"Treatment session {session_id} not found")
            return Response({"errors": ["Treatment session not found."]}, status=status.HTTP_404_NOT_FOUND)
        if session.status not in ['pending', 'skipped']:
            return Response({"errors": ["Only pending or skipped treatment sessions can be deleted."]}, status=status.HTTP_400_BAD_REQUEST)
        if session.before_photos.exists() or session.after_photos.exists() or session.final_evaluation is not None:
            return Response({"errors": ["Cannot delete sessions with photos or final evaluation."]}, status=status.HTTP_400_BAD_REQUEST)
        session.delete()
        logger.debug(f"Deleted treatment session ID: {session_id} by user: {request.user.email}")
        return Response({"message": "Treatment session successfully deleted."}, status=status.HTTP_204_NO_CONTENT)
class FriendListView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get(self, request):
        friends = request.user.friends.all().order_by('email')
        paginator = self.pagination_class()
        result_page = paginator.paginate_queryset(friends, request)
        serializer = UserSerializer(result_page, many=True)
        logger.debug(f"Returning {len(result_page)} friends for user {request.user.email}")
        return paginator.get_paginated_response(serializer.data)
class FinishCaseView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, case_id):
        if request.user.user_type != 'doctor':
            logger.error(f"User {request.user.email} is not a doctor")
            return Response({"errors": ["Only doctors can finish cases."]}, status=status.HTTP_403_FORBIDDEN)
        try:
            case = Case.objects.get(id=case_id)
        except Case.DoesNotExist:
            logger.error(f"Case {case_id} not found")
            return Response({"errors": ["Case not found."]}, status=status.HTTP_404_NOT_FOUND)
        if case.status != 'active':
            return Response({"errors": ["Only active cases can be finished."]}, status=status.HTTP_400_BAD_REQUEST)
        if not case.group:
            return Response({"errors": ["Case must be assigned to a group."]}, status=status.HTTP_400_BAD_REQUEST)
        sessions = TreatmentSession.objects.filter(case=case)
        if not sessions.exists():
            return Response({"errors": ["Case must have at least one treatment session."]}, status=status.HTTP_400_BAD_REQUEST)
        unevaluated_sessions = sessions.exclude(status='evaluated')
        if unevaluated_sessions.exists():
            return Response({"errors": ["All treatment sessions must be evaluated before finishing the case."]}, status=status.HTTP_400_BAD_REQUEST)
        invalid_evaluations = sessions.filter(final_evaluation__isnull=True)
        if invalid_evaluations.exists():
            return Response({"errors": ["All evaluated treatment sessions must have a final evaluation."]}, status=status.HTTP_400_BAD_REQUEST)
        avg_evaluation = sessions.aggregate(Avg('final_evaluation'))['final_evaluation__avg']
        final_mark = round(avg_evaluation)
        case.final_mark = final_mark
        case.status = 'completed'
        case.save()
        logger.debug(f"Case {case_id} finished by user {request.user.email} with final mark {final_mark}")
        return Response(CaseSerializer(case).data, status=status.HTTP_200_OK)
class DoctorListView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get(self, request):
        if request.user.user_type != 'student':
            logger.error(f"User {request.user.email} is not a student")
            return Response({"errors": ["Only students can view the list of doctors."]}, status=status.HTTP_403_FORBIDDEN)
        doctors = User.objects.filter(user_type='doctor').order_by('email')
        paginator = self.pagination_class()
        result_page = paginator.paginate_queryset(doctors, request)
        serializer = DoctorProfileSerializer(DoctorProfile.objects.filter(user__in=doctors), many=True)
        logger.debug(f"Returning {len(result_page)} doctors for user {request.user.email}")
        return paginator.get_paginated_response(serializer.data)

class DoctorFriendListView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get(self, request):
        if request.user.user_type != 'doctor':
            logger.error(f"User {request.user.email} is not a doctor")
            return Response({"errors": ["Only doctors can view their student friends."]}, status=status.HTTP_403_FORBIDDEN)
        friends = request.user.friends.filter(user_type='student')
        students_without_group = friends.exclude(student_groups__isnull=False)
        paginator = self.pagination_class()
        result_page = paginator.paginate_queryset(students_without_group, request)
        serializer = LimitedStudentSerializer(StudentProfile.objects.filter(user__in=result_page), many=True)
        logger.debug(f"Returning {len(result_page)} student friends without groups for doctor {request.user.email}")
        return paginator.get_paginated_response(serializer.data)

class StudentGroupCaseListView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get(self, request):
        if request.user.user_type != 'student':
            logger.error(f"User {request.user.email} is not a student")
            return Response({"errors": ["Only students can view their group's cases."]}, status=status.HTTP_403_FORBIDDEN)
        groups = Group.objects.filter(students=request.user)
        if not groups.exists():
            logger.debug(f"User {request.user.email} is not in any group")
            return Response({"errors": ["You are not a member of any group."]}, status=status.HTTP_400_BAD_REQUEST)
        filter_by = request.query_params.get('filter_by', 'all')
        valid_filters = ['all', 'pending', 'active', 'completed', 'rejected']
        if filter_by not in valid_filters:
            return Response({"errors": ["Invalid filter_by value. Must be one of: all, pending, active, completed, rejected."]},
                           status=status.HTTP_400_BAD_REQUEST)
        cases = Case.objects.filter(group__in=groups)
        if filter_by != 'all':
            cases = cases.filter(status=filter_by)
        paginator = self.pagination_class()
        result_page = paginator.paginate_queryset(cases, request)
        serializer = CaseSerializer(result_page, many=True)
        logger.debug(f"Returning {len(result_page)} cases for student {request.user.email} across {groups.count()} groups")
        return paginator.get_paginated_response(serializer.data)