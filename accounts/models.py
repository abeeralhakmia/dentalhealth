from django.db import models
from django.contrib.auth.models import AbstractUser
import uuid
from datetime import date
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
def treatment_session_photo_upload_to(instance, filename):
    return f'treatment_session_photos/{uuid.uuid4()}/{filename}'

def case_photo_upload_to(instance, filename):
    ext = filename.split('.')[-1]
    return f"cases/photos/{uuid.uuid4()}.{ext}"

class User(AbstractUser):
    USER_TYPE_CHOICES = (
        ('patient', 'Patient'),
        ('student', 'Student'),
        ('doctor', 'Doctor'),
    )
    user_type = models.CharField(max_length=10, choices=USER_TYPE_CHOICES, default='patient')
    email = models.EmailField(_('email address'), unique=True)
    friends = models.ManyToManyField(
        'self',
        through='FriendRequest',
        through_fields=('from_user', 'to_user'),
        symmetrical=False,
        related_name='friendships'
    )

    class Meta:
        db_table = 'auth_user'
        indexes = [
            models.Index(fields=['username']),
            models.Index(fields=['email']),
        ]

    def __str__(self):
        return self.username

class Specialty(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name

class PatientProfile(models.Model):
    GENDER_CHOICES = (
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='patient_profile')
    profile_image = models.ImageField(upload_to='profiles/patients/', blank=True, null=True)
    phone = models.CharField(max_length=15, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True)
    birthdate = models.DateField(blank=True, null=True)
    age = models.PositiveIntegerField(blank=True, null=True)
    birthplace = models.CharField(max_length=100, blank=True)
    chronic_diseases = models.TextField(default='nothing')
    additional_info = models.TextField(blank=True)

    def save(self, *args, **kwargs):
        if self.birthdate:
            today = date.today()
            self.age = today.year - self.birthdate.year - ((today.month, today.day) < (self.birthdate.month, self.birthdate.day))
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.username}'s Patient Profile"

class StudentProfile(models.Model):
    GENDER_CHOICES = (
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    )
    SPECIALTY_CHOICES = (
        ('dentistry', 'Dentistry'),
        ('oral_surgery', 'Oral Surgery'),
        ('orthodontics', 'Orthodontics'),
        ('prosthodontics', 'Prosthodontics'),
        ('pediatrics', 'Pediatrics'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')
    profile_image = models.ImageField(upload_to='profiles/students/', blank=True, null=True)
    phone = models.CharField(max_length=15, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True)
    birthdate = models.DateField(blank=True, null=True)
    age = models.PositiveIntegerField(blank=True, null=True)
    birthplace = models.CharField(max_length=100, blank=True)
    specialty = models.CharField(max_length=20, choices=SPECIALTY_CHOICES)
    years_of_teaching = models.PositiveIntegerField(default=1, choices=[(i, i) for i in range(1, 9)])
    wanted_groups = models.PositiveIntegerField(default=1)

    def save(self, *args, **kwargs):
        if self.birthdate:
            today = date.today()
            self.age = today.year - self.birthdate.year - ((today.month, today.day) < (self.birthdate.month, self.birthdate.day))
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.username}'s Student Profile"

class DoctorProfile(models.Model):
    GENDER_CHOICES = (
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    )
    SPECIALTY_CHOICES = (
        ('dentistry', 'Dentistry'),
        ('oral_surgery', 'Oral Surgery'),
        ('orthodontics', 'Orthodontics'),
        ('prosthodontics', 'Prosthodontics'),
        ('pediatrics', 'Pediatrics'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='doctor_profile')
    profile_image = models.ImageField(upload_to='profiles/doctors/', blank=True, null=True)
    phone = models.CharField(max_length=15, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True)
    birthdate = models.DateField(blank=True, null=True)
    age = models.PositiveIntegerField(blank=True, null=True)
    birthplace = models.CharField(max_length=100, blank=True)
    specialty = models.CharField(max_length=20, choices=SPECIALTY_CHOICES)
    years_of_teaching = models.PositiveIntegerField(default=1, choices=[(i, i) for i in range(1, 9)])
    wanted_groups = models.PositiveIntegerField(default=1)

    def save(self, *args, **kwargs):
        if self.birthdate:
            today = date.today()
            self.age = today.year - self.birthdate.year - ((today.month, today.day) < (self.birthdate.month, self.birthdate.day))
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.username}'s Doctor Profile"

class CasePhoto(models.Model):
    case = models.ForeignKey('Case', on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to=case_photo_upload_to)

    def __str__(self):
        return f"Photo for Case {self.case.id}"

class Group(models.Model):
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('full', 'Full'),
        ('deactivated', 'Deactivated'),
    )
    name = models.CharField(max_length=100, unique=True)
    students = models.ManyToManyField(User, limit_choices_to={'user_type': 'student'}, related_name='student_groups')
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='active')
    current_case_number = models.PositiveIntegerField(default=0)
    max_case_number = models.PositiveIntegerField()

    def __str__(self):
        return self.name

class Case(models.Model):
    PAIN_TYPE_CHOICES = (
        ('throbbing', 'Throbbing'),
        ('sharp', 'Sharp'),
        ('continuous', 'Continuous'),
        ('intermittent', 'Intermittent'),
    )
    PAIN_LOCATION_CHOICES = (
        ('mandible', 'Mandible'),
        ('maxilla', 'Maxilla'),
        ('right', 'Right'),
        ('left', 'Left'),
    )
    PAIN_DURATION_CHOICES = (
        ('less_than_a_day', 'Less than a day'),
        ('1-3_days', '1-3 days'),
        ('a_week', 'A week'),
        ('more_than_a_week', 'More than a week'),
    )
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('active', 'Active'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
    )
    patient = models.ForeignKey('User', on_delete=models.CASCADE, related_name='cases', limit_choices_to={'user_type': 'patient'})
    group = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, blank=True, related_name='cases')
    title = models.CharField(max_length=100, blank=True, null=True)
    description = models.TextField()
    pain_type = models.CharField(max_length=20, choices=PAIN_TYPE_CHOICES, blank=True, null=True)
    pain_location = models.CharField(max_length=20, choices=PAIN_LOCATION_CHOICES, blank=True, null=True)
    pain_duration = models.CharField(max_length=20, choices=PAIN_DURATION_CHOICES, blank=True, null=True)
    treated_before = models.BooleanField(default=False)
    physician_notes = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    final_mark = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'cases'
        indexes = [
            models.Index(fields=['patient', 'status']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"Case {self.title or self.id} for {self.patient.username}"

class TreatmentSessionPhoto(models.Model):
    image = models.ImageField(upload_to=treatment_session_photo_upload_to)

    def __str__(self):
        return f"Photo {self.id} for TreatmentSession"

class TreatmentSession(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('done', 'Done'),
        ('evaluated', 'Evaluated'),
        ('skipped', 'Skipped'),
    )
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='treatment_sessions')
    group = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, related_name='treatment_sessions')
    date = models.DateField()
    number = models.PositiveIntegerField()
    description = models.TextField(blank=True)
    before_photos = models.ManyToManyField(TreatmentSessionPhoto, related_name='before_sessions', blank=True)
    after_photos = models.ManyToManyField(TreatmentSessionPhoto, related_name='after_sessions', blank=True)
    final_evaluation = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(100)])
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = ['case', 'number']
        indexes = [
            models.Index(fields=['case', 'status']),
        ]

    def __str__(self):
        return f"Session {self.number} for {self.case.title}"

    def save(self, *args, **kwargs):
        if not self.number:
            # Auto-increment number based on the case
            max_number = TreatmentSession.objects.filter(case=self.case).aggregate(models.Max('number'))['number__max'] or 0
            self.number = max_number + 1
        super().save(*args, **kwargs)

    def clean(self):
        # Ensure group matches case's group
        if self.case.group and self.group != self.case.group:
            raise ValidationError("Group must match the case's assigned group.")
        # Ensure final_evaluation is only set when status is 'done'
        if self.final_evaluation is not None and self.status != 'done':
            raise ValidationError("Final evaluation can only be set when status is 'done'.")
        # Ensure before_photos and after_photos have at most 2 photos
        if self.before_photos.count() > 2:
            raise ValidationError("Before photos cannot exceed 2.")
        if self.after_photos.count() > 2:
            raise ValidationError("After photos cannot exceed 2.")

class FriendRequest(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    )
    from_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_friend_requests')
    to_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_friend_requests')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Friend Request from {self.from_user.email} to {self.to_user.email} ({self.status})"

class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('friend_request_accepted', 'Friend Request Accepted'),
        ('friend_request_rejected', 'Friend Request Rejected'),
        ('friend_request_cancelled', 'Friend Request Cancelled'),
        ('friend_removed', 'Friend Removed'),
        ('welcome', 'Welcome'),
    )
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='notifications', on_delete=models.CASCADE)
    message = models.CharField(max_length=255)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)  # Temporary
    object_id = models.PositiveIntegerField(null=True, blank=True)  # Temporary
    content_object = GenericForeignKey('content_type', 'object_id')
    notification_type = models.CharField(max_length=50, choices=NOTIFICATION_TYPES)
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        indexes = [
            models.Index(fields=['recipient', 'created_at']),
        ]