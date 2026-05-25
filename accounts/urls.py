from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    # Authentication
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', views.LoginView.as_view(), name='login'),
    path('logout/', views.LogoutView.as_view(), name='logout'),
    path('delete-account/', views.DeleteAccountView.as_view(), name='delete_account'),
    path('token/', views.CustomTokenObtainPairView.as_view(), name='token_obtain_pair'),

    # Profile
    path('profile/', views.ProfileView.as_view(), name='profile'),

    # Friend Requests
    path('friend-requests/', views.FriendRequestCreateView.as_view(), name='friend_request_create'),
    path('friend-requests/send/', views.FriendRequestCreateView.as_view(), name='friend_request_send'),
    path('friend-requests/list/', views.FriendRequestListView.as_view(), name='friend_request_list'),
    path('friend-requests/<int:pk>/action/', views.FriendRequestActionView.as_view(), name='friend_request_action'),
    path('friends/', views.FriendListView.as_view(), name='friend_list'),
    path('friend-requests/<int:pk>/cancel/', views.FriendRequestCancelView.as_view(), name='friend_request_cancel'),
    path('friends/<int:friend_id>/remove/', views.FriendRemoveView.as_view(), name='friend_remove'),
    # Cases
    path('cases/', views.CaseCreateView.as_view(), name='case_create'),
    path('cases/patient/', views.PatientCaseListView.as_view(), name='patient_case_list'),
    path('cases/doctor/', views.DoctorCaseListView.as_view(), name='doctor_case_list'),
    path('cases/<int:case_id>/status/', views.CaseStatusUpdateView.as_view(), name='case_status_update'),
    path('cases/<int:case_id>/accept/', views.CaseAcceptView.as_view(), name='case_accept'),
    path('cases/<int:case_id>/finish/', views.FinishCaseView.as_view(), name='case_finish'),
    path('patient-cases/', views.PatientCaseListView.as_view(), name='patient_case_list'),
     path('doctor-cases/', views.DoctorCaseListView.as_view(), name='doctor_case_list'),
    # Groups
    path('groups/', views.GroupCreateView.as_view(), name='group_create'),
    path('groups/<int:group_id>/', views.GroupEditView.as_view(), name='group_edit'),
    path('groups/<int:group_id>/delete/', views.GroupDeleteView.as_view(), name='group_delete'),
    path('groups/list/', views.GroupListView.as_view(), name='group_list'),
    path('groups/<int:group_id>/cases/', views.GroupCaseListView.as_view(), name='group_case_list'),

    # Treatment Sessions
    path('treatment-sessions/', views.TreatmentSessionCreateView.as_view(), name='treatment_session_create'),
    path('treatment-sessions/<int:session_id>/', views.TreatmentSessionUpdateView.as_view(), name='treatment_session_update'),
    path('treatment-sessions/<int:session_id>/delete/', views.TreatmentSessionDeleteView.as_view(), name='treatment_session_delete'),
    path('cases/<int:case_id>/sessions/', views.TreatmentSessionListView.as_view(), name='treatment_session_list'),

    # Notifications
    path('notifications/', views.NotificationListView.as_view(), name='notification_list'),
    path('notifications/<int:notification_id>/read/', views.NotificationMarkReadView.as_view(), name='notification_mark_read'),
    path('notifications/mark-all-read/', views.NotificationMarkAllReadView.as_view(), name='notification_mark_all_read'),

    path('doctors/', views.DoctorListView.as_view(), name='doctor_list'),
    path('doctor-friends/', views.DoctorFriendListView.as_view(), name='doctor_friend_list'),
    path('cases/student/', views.StudentGroupCaseListView.as_view(), name='student_group_case_list')
]