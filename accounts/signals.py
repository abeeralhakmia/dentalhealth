from django.db.models.signals import post_save
from django.dispatch import receiver
from accounts.models import Case, TreatmentSession, FriendRequest, Group, Notification, User
from django.contrib.contenttypes.models import ContentType
import logging

logger = logging.getLogger(__name__)

@receiver(post_save, sender=Case)
def create_case_notification(sender, instance, created, **kwargs):
    content_type = ContentType.objects.get_for_model(Case)
    if created:
        # Notify doctors about a new case
        doctors = User.objects.filter(user_type='doctor')
        for doctor in doctors:
            logger.debug(f"Creating notification for new case {instance.id} to doctor {doctor.email}")
            Notification.objects.create(
                recipient=doctor,
                message=f"New case '{instance.title or instance.id}' submitted by {instance.patient.email}",
                notification_type="case_created",
                content_type=content_type,
                object_id=instance.id
            )
    else:
        # Notify patient if case status changes to accepted or rejected
        if instance.status in ['accepted', 'rejected']:
            logger.debug(f"Creating notification for case {instance.id} status change to {instance.patient.email}")
            Notification.objects.create(
                recipient=instance.patient,
                message=f"Your case '{instance.title or instance.id}' has been {instance.status}",
                notification_type="case_status_changed",
                content_type=content_type,
                object_id=instance.id
            )
        # Notify students in the group if the case is assigned to a group
        try:
            old_instance = sender.objects.get(id=instance.id)
            if instance.group and (created or instance.group != old_instance.group):
                for student in instance.group.students.all():
                    logger.debug(f"Creating notification for case {instance.id} assignment to student {student.email}")
                    Notification.objects.create(
                        recipient=student,
                        message=f"Case '{instance.title or instance.id}' assigned to your group '{instance.group.name}'",
                        notification_type="case_assigned",
                        content_type=content_type,
                        object_id=instance.id
                    )
        except sender.DoesNotExist:
            logger.warning(f"Could not fetch old instance for case {instance.id} during group assignment check")

@receiver(post_save, sender=TreatmentSession)
def create_session_notification(sender, instance, created, **kwargs):
    content_type = ContentType.objects.get_for_model(TreatmentSession)
    if created:
        # Notify students in the group about a new session
        if instance.group:
            for student in instance.group.students.all():
                logger.debug(f"Creating notification for new session {instance.id} to student {student.email}")
                Notification.objects.create(
                    recipient=student,
                    message=f"New treatment session {instance.number} created for case '{instance.case.title or instance.case.id}'",
                    notification_type="session_created",
                    content_type=content_type,
                    object_id=instance.id
                )
        # Notify patient about a new session
        logger.debug(f"Creating notification for new session {instance.id} to patient {instance.case.patient.email}")
        Notification.objects.create(
            recipient=instance.case.patient,
            message=f"New treatment session {instance.number} created for your case '{instance.case.title or instance.case.id}'",
            notification_type="session_created",
            content_type=content_type,
            object_id=instance.id
        )
    else:
        # Notify doctors if a session is marked as 'done' or 'skipped'
        if instance.status in ['done', 'skipped']:
            doctors = User.objects.filter(user_type='doctor')
            for doctor in doctors:
                logger.debug(f"Creating notification for session {instance.id} status {instance.status} to doctor {doctor.email}")
                Notification.objects.create(
                    recipient=doctor,
                    message=f"Session {instance.number} for case '{instance.case.title or instance.case.id}' marked as {instance.status}",
                    notification_type="session_status_changed",
                    content_type=content_type,
                    object_id=instance.id
                )

@receiver(post_save, sender=FriendRequest)
def create_friend_request_notification(sender, instance, created, **kwargs):
    if created:
        # Notify doctor about a new friend request
        logger.debug(f"Creating notification for friend request {instance.id} to {instance.to_user.email}")
        Notification.objects.create(
            recipient=instance.to_user,
            message=f"Friend request from {instance.from_user.email}",
            notification_type="friend_request",
            content_type=ContentType.objects.get_for_model(FriendRequest),
            object_id=instance.id
        )
    elif instance.status == 'accepted':
        # Notify student when friend request is accepted
        logger.debug(f"Creating notification for friend request {instance.id} acceptance to {instance.from_user.email}")
        Notification.objects.create(
            recipient=instance.from_user,
            message=f"Friend request accepted by {instance.to_user.email}",
            notification_type="friend_request_accepted",
            content_type=ContentType.objects.get_for_model(FriendRequest),
            object_id=instance.id
        )

@receiver(post_save, sender=Group)
def create_group_status_notification(sender, instance, created, **kwargs):
    if not created:
        try:
            old_instance = sender.objects.get(id=instance.id)
            if instance.status != old_instance.status:
                content_type = ContentType.objects.get_for_model(Group)
                for student in instance.students.all():
                    logger.debug(f"Creating notification for group {instance.id} status change to {student.email}")
                    Notification.objects.create(
                        recipient=student,
                        message=f"Group '{instance.name}' status changed to {instance.status}",
                        notification_type="group_status_changed",
                        content_type=content_type,
                        object_id=instance.id
                    )
        except sender.DoesNotExist:
            logger.warning(f"Could not fetch old instance for group {instance.id} during status change check")