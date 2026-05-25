from rest_framework import serializers
from .models import User, PatientProfile, StudentProfile, DoctorProfile, Case, CasePhoto, Group, TreatmentSession, TreatmentSessionPhoto, FriendRequest, Notification
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q
import logging
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
logger = logging.getLogger(__name__)


class LimitedUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'user_type', 'first_name', 'last_name')
class LimitedStudentSerializer(serializers.ModelSerializer):
    user = LimitedUserSerializer(read_only=True)
    class Meta:
        model = StudentProfile
        fields = ('id', 'user', 'specialty', 'years_of_teaching')
class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    # Override default fields to use 'email' instead of 'username'
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True)

    # Remove the default 'username' field
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields.pop('username', None)  # Remove default username field

    def validate(self, attrs):
        # Map 'email' to 'username' for authentication
        attrs['username'] = attrs.pop('email')
        return super().validate(attrs)

class UserSerializer(serializers.ModelSerializer):
    friends = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'user_type', 'first_name', 'last_name', 'friends')

    def get_friends(self, obj):
        friends = obj.friends.all().distinct()
        logger.debug("Serializing friends for %s: %s", obj.email, list(friends.values_list('email', flat=True)))
        return LimitedUserSerializer(friends, many=True, context=self.context).data

class FriendRequestSerializer(serializers.ModelSerializer):
    from_user = LimitedUserSerializer(read_only=True)
    to_user = LimitedUserSerializer(read_only=True)
    to_user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(user_type='doctor'),
        source='to_user',
        write_only=True
    )

    class Meta:
        model = FriendRequest
        fields = ['id', 'from_user', 'to_user', 'to_user_id', 'status', 'created_at', 'updated_at']
        read_only_fields = ['from_user', 'to_user', 'status', 'created_at', 'updated_at']

    def validate_to_user_id(self, value):
        if self.context['request'].user.user_type != 'student':
            raise serializers.ValidationError("Only students can send friend requests.")
        if value.user_type != 'doctor':
            raise serializers.ValidationError("Friend requests can only be sent to doctors.")
        if value == self.context['request'].user:
            raise serializers.ValidationError("You cannot send a friend request to yourself.")
        if FriendRequest.objects.filter(
            from_user=self.context['request'].user,
            to_user=value,
            status__in=['pending', 'accepted']
        ).exists():
            raise serializers.ValidationError("A pending or accepted friend request already exists.")
        return value

    def create(self, validated_data):
        validated_data['from_user'] = self.context['request'].user
        return FriendRequest.objects.create(**validated_data)
#===============================================================================
class FriendRequestActionSerializer(serializers.ModelSerializer):
    from_user = UserSerializer(read_only=True)
    to_user = UserSerializer(read_only=True)
    action = serializers.ChoiceField(choices=['accept', 'reject'], write_only=True)

    class Meta:
        model = FriendRequest
        fields = ['id', 'from_user', 'to_user', 'status', 'created_at', 'updated_at', 'action']
        read_only_fields = ['from_user', 'to_user', 'status', 'created_at', 'updated_at']
#===============================================================================

class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    fullname = serializers.CharField(max_length=255, required=True)
    phone = serializers.CharField(max_length=15, required=True)
    password = serializers.CharField(write_only=True, required=True)
    user_type = serializers.ChoiceField(choices=User.USER_TYPE_CHOICES, write_only=True)

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Email is already in use.")
        return value

    def validate_user_type(self, value):
        if value not in dict(User.USER_TYPE_CHOICES).keys():
            raise serializers.ValidationError("Invalid user type.")
        return value

    def create(self, validated_data):
        fullname = validated_data.pop('fullname')
        names = fullname.split(' ', 1)
        first_name = names[0]
        last_name = names[1] if len(names) > 1 else ''

        user = User.objects.create_user(
            username=validated_data['email'],
            email=validated_data['email'],
            first_name=first_name,
            last_name=last_name,
            user_type=validated_data['user_type'],
            password=validated_data['password']
        )

        if user.user_type == 'patient':
            PatientProfile.objects.create(
                user=user,
                phone=validated_data['phone']
            )
        elif user.user_type == 'student':
            StudentProfile.objects.create(
                user=user,
                phone=validated_data['phone'],
                specialty='dentistry',
                years_of_teaching=1,
                wanted_groups=1
            )
        elif user.user_type == 'doctor':
            DoctorProfile.objects.create(
                user=user,
                phone=validated_data['phone'],
                specialty='dentistry',
                years_of_teaching=1,
                wanted_groups=1
            )

        return user

class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, required=True)

    def validate(self, data):
        email = data.get('email')
        password = data.get('password')
        user = User.objects.filter(email=email).first()

        if user is None or not user.check_password(password):
            raise serializers.ValidationError("Invalid email or password.")
        if not user.is_active:
            raise serializers.ValidationError("User account is disabled.")

        data['user'] = user
        return data

class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(required=True)

    def validate_refresh(self, value):
        try:
            RefreshToken(value)
        except Exception as e:
            logger.error(f"Token validation error: {str(e)}")
            raise serializers.ValidationError(f"Invalid refresh token: {str(e)}")
        return value

class PatientProfileSerializer(serializers.ModelSerializer):
    user = LimitedUserSerializer(read_only=True)

    class Meta:
        model = PatientProfile
        fields = ['user', 'profile_image', 'phone', 'gender', 'birthdate', 'age', 'birthplace', 'chronic_diseases', 'additional_info']

class StudentProfileSerializer(serializers.ModelSerializer):
    user = LimitedUserSerializer(read_only=True)

    class Meta:
        model = StudentProfile
        fields = ['user', 'profile_image', 'phone', 'gender', 'birthdate', 'age', 'birthplace', 'specialty', 'years_of_teaching', 'wanted_groups']

class DoctorProfileSerializer(serializers.ModelSerializer):
    user = LimitedUserSerializer(read_only=True)

    class Meta:
        model = DoctorProfile
        fields = ['user', 'profile_image', 'phone', 'gender', 'birthdate', 'age', 'birthplace', 'specialty', 'years_of_teaching', 'wanted_groups']

class CasePhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = CasePhoto
        fields = ['image']

class CaseSerializer(serializers.ModelSerializer):
    photos = CasePhotoSerializer(many=True, read_only=True)
    patient = LimitedUserSerializer(read_only=True)
    uploaded_photos = serializers.ListField(
        child=serializers.ImageField(max_length=None, allow_empty_file=False, use_url=False),
        write_only=True, required=False, max_length=3
    )

    class Meta:
        model = Case
        fields = ['id', 'patient', 'group', 'title', 'description', 'pain_type', 'pain_location', 'pain_duration', 'treated_before', 'physician_notes', 'status', 'final_mark', 'created_at', 'updated_at', 'photos', 'uploaded_photos']
        read_only_fields = ['patient', 'created_at', 'updated_at']

    def validate_uploaded_photos(self, value):
        if len(value) > 3:
            raise serializers.ValidationError("A maximum of three photos can be uploaded.")
        for photo in value:
            if photo.size > 5 * 1024 * 1024:
                raise serializers.ValidationError("Each photo must be less than 5MB.")
            if not photo.content_type in ['image/jpeg', 'image/png']:
                raise serializers.ValidationError(
                    f"File extension '{photo.content_type.split('/')[-1]}' is not allowed. "
                    "Allowed extensions are: jpg, jpeg, png."
                )
        return value

    def create(self, validated_data):
        uploaded_photos = validated_data.pop('uploaded_photos', [])
        logger.debug("Validated data: %s", validated_data)
        logger.debug("Uploaded photos: %s", uploaded_photos)
        case = Case.objects.create(**validated_data)
        for photo in uploaded_photos:
            logger.debug("Creating CasePhoto for: %s", photo.name)
            CasePhoto.objects.create(case=case, image=photo)
        return case

class CaseStatusUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Case
        fields = ['status']

class CaseAcceptSerializer(serializers.ModelSerializer):
    group = serializers.PrimaryKeyRelatedField(queryset=Group.objects.all())

    class Meta:
        model = Case
        fields = ['group']

    def validate_group(self, value):
        if value.status != 'active':
            raise serializers.ValidationError("The group must be active.")
        if value.current_case_number >= value.max_case_number:
            raise serializers.ValidationError("The group is full and cannot accept more cases.")
        if Case.objects.filter(group=value, id=self.instance.id).exists():
            raise serializers.ValidationError("This case is already assigned to the group.")
        return value

class GroupSerializer(serializers.ModelSerializer):
    students = LimitedUserSerializer(many=True, read_only=True)
    students_ids = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(user_type='student'),
        source='students',
        many=True,
        write_only=True
    )

    class Meta:
        model = Group
        fields = ['id', 'name', 'students', 'students_ids', 'status', 'current_case_number', 'max_case_number']
        read_only_fields = ['students']

    def validate_name(self, value):
        if self.instance is None and Group.objects.filter(name=value).exists():
            raise serializers.ValidationError("A group with this name already exists.")
        return value

    def validate_students_ids(self, value):
        if not value:
            raise serializers.ValidationError("At least one student must be assigned to the group.")
        for student in value:
            if student.user_type != 'student':
                raise serializers.ValidationError(f"User {student.email} is not a student.")
            existing_groups = Group.objects.filter(students=student).exclude(id=self.instance.id if self.instance else None)
            if existing_groups.exists():
                raise serializers.ValidationError(f"Student {student.email} is already assigned to another group.")
        return value

    def validate_max_case_number(self, value):
        if value <= 0:
            raise serializers.ValidationError("Maximum case number must be greater than 0.")
        if self.instance and self.instance.current_case_number > value:
            raise serializers.ValidationError(
                "Maximum case number cannot be less than current case number."
            )
        return value

    def validate(self, data):
        if data.get('status') == 'full' and data.get('current_case_number', 0) < data.get('max_case_number'):
            raise serializers.ValidationError(
                "Group cannot be marked as 'full' if current case number is less than max case number."
            )
        return data

class TreatmentSessionPhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = TreatmentSessionPhoto
        fields = ['image']

class TreatmentSessionSerializer(serializers.ModelSerializer):
    before_photos = TreatmentSessionPhotoSerializer(many=True, read_only=True)
    after_photos = TreatmentSessionPhotoSerializer(many=True, read_only=True)
    uploaded_before_photos = serializers.ListField(
        child=serializers.ImageField(max_length=None, allow_empty_file=False, use_url=False),
        write_only=True, required=False, max_length=2
    )
    uploaded_after_photos = serializers.ListField(
        child=serializers.ImageField(max_length=None, allow_empty_file=False, use_url=False),
        write_only=True, required=False, max_length=2
    )

    class Meta:
        model = TreatmentSession
        fields = [
            'id', 'case', 'group', 'date', 'number', 'description',
            'before_photos', 'after_photos', 'uploaded_before_photos', 'uploaded_after_photos',
            'final_evaluation', 'status', 'notes'
        ]
        read_only_fields = ['group', 'number', 'before_photos', 'after_photos']

    def validate_case(self, value):
        if not value.group:
            raise serializers.ValidationError("The case must be assigned to a group.")
        return value

    def validate_uploaded_before_photos(self, value):
        if len(value) > 2:
            raise serializers.ValidationError("A maximum of two before photos can be uploaded.")
        for photo in value:
            if photo.size > 5 * 1024 * 1024:
                raise serializers.ValidationError("Each photo must be less than 5MB.")
            if not photo.content_type in ['image/jpeg', 'image/png']:
                raise serializers.ValidationError(
                    f"File extension '{photo.content_type.split('/')[-1]}' is not allowed. "
                    "Allowed extensions are: jpg, jpeg, png."
                )
        return value

    def validate_uploaded_after_photos(self, value):
        if len(value) > 2:
            raise serializers.ValidationError("A maximum of two after photos can be uploaded.")
        for photo in value:
            if photo.size > 5 * 1024 * 1024:
                raise serializers.ValidationError("Each photo must be less than 5MB.")
            if not photo.content_type in ['image/jpeg', 'image/png']:
                raise serializers.ValidationError(
                    f"File extension '{photo.content_type.split('/')[-1]}' is not allowed. "
                    "Allowed extensions are: jpg, jpeg, png."
                )
        return value

    def validate(self, data):
        user = self.context['request'].user
        instance = self.instance

        if not instance:
            if user.user_type != 'doctor':
                raise serializers.ValidationError("Only doctors can create treatment sessions.")
            if 'case' not in data:
                raise serializers.ValidationError("Case ID is required.")
            if 'date' not in data:
                raise serializers.ValidationError("Date is required.")

        if instance:
            if 'status' in data:
                new_status = data['status']
                if new_status == 'done':
                    if user.user_type != 'student' or not instance.group.students.filter(id=user.id).exists():
                        raise serializers.ValidationError("Only students in the group can mark the session as done.")
                    if 'uploaded_before_photos' not in data or len(data['uploaded_before_photos']) != 2:
                        raise serializers.ValidationError("Exactly two before photos are required to mark the session as done.")
                    if 'uploaded_after_photos' not in data or len(data['uploaded_after_photos']) != 2:
                        raise serializers.ValidationError("Exactly two after photos are required to mark the session as done.")
                    if 'description' not in data or not data['description']:
                        raise serializers.ValidationError("Description is required to mark the session as done.")
                elif new_status == 'evaluated':
                    if user.user_type != 'doctor':
                        raise serializers.ValidationError("Only doctors can mark the session as evaluated.")
                    if instance.status != 'done':
                        raise serializers.ValidationError("Session must be done before it can be evaluated.")
                    if 'final_evaluation' not in data or data['final_evaluation'] is None:
                        raise serializers.ValidationError("Final evaluation is required to mark the session as evaluated.")
                elif new_status == 'skipped':
                    if 'notes' not in data or not data['notes']:
                        raise serializers.ValidationError("Notes are required to mark the session as skipped.")
            if 'final_evaluation' in data and data['final_evaluation'] is not None:
                if user.user_type != 'doctor':
                    raise serializers.ValidationError("Only doctors can set the final evaluation.")
                if instance.status != 'done':
                    raise serializers.ValidationError("Final evaluation can only be set when status is 'done'.")

        return data

    def create(self, validated_data):
        uploaded_before_photos = validated_data.pop('uploaded_before_photos', [])
        uploaded_after_photos = validated_data.pop('uploaded_after_photos', [])
        case = validated_data['case']
        validated_data['group'] = case.group
        session = TreatmentSession.objects.create(**validated_data)
        for photo in uploaded_before_photos:
            photo_obj = TreatmentSessionPhoto.objects.create(image=photo)
            session.before_photos.add(photo_obj)
        for photo in uploaded_after_photos:
            photo_obj = TreatmentSessionPhoto.objects.create(image=photo)
            session.after_photos.add(photo_obj)
        return session

    def update(self, instance, validated_data):
        uploaded_before_photos = validated_data.pop('uploaded_before_photos', [])
        uploaded_after_photos = validated_data.pop('uploaded_after_photos', [])
        instance = super().update(instance, validated_data)
        if uploaded_before_photos:
            instance.before_photos.clear()
            for photo in uploaded_before_photos:
                photo_obj = TreatmentSessionPhoto.objects.create(image=photo)
                instance.before_photos.add(photo_obj)
        if uploaded_after_photos:
            instance.after_photos.clear()
            for photo in uploaded_after_photos:
                photo_obj = TreatmentSessionPhoto.objects.create(image=photo)
                instance.after_photos.add(photo_obj)
        return instance

class NotificationSerializer(serializers.ModelSerializer):
    content_object = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ['id', 'recipient', 'message', 'notification_type', 'content_type', 'object_id', 'content_object', 'is_read', 'created_at']
        read_only_fields = ['recipient', 'message', 'notification_type', 'content_type', 'object_id', 'content_object', 'created_at']

    def get_content_object(self, obj):
        if not obj.content_type or not obj.object_id:
            return None
        try:
            model_class = obj.content_type.model_class()
            instance = model_class.objects.get(id=obj.object_id)
            if model_class == Case:
                return CaseSerializer(instance).data
            elif model_class == TreatmentSession:
                return TreatmentSessionSerializer(instance).data
            elif model_class == FriendRequest:
                return FriendRequestSerializer(instance).data
            elif model_class == Group:
                return GroupSerializer(instance).data
            return None
        except Exception as e:
            logger.error(f"Error serializing content object: {str(e)}")
            return None