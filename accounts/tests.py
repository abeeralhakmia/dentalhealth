import logging
from django.test import TestCase
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from accounts.models import PatientProfile, StudentProfile, DoctorProfile
from rest_framework import status
from datetime import datetime
import random
from decouple import config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.handlers.RotatingFileHandler('api_test_results.log', maxBytes=10*1024*1024, backupCount=5),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

User = get_user_model()

class APITests(TestCase):
    def setUp(self):
        """Set up the test client and clear test data."""
        self.client = APIClient()
        self.base_url = "/api/"
        self.timestamp = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{random.randint(1000, 9999)}"
        self.clear_database()

    def clear_database(self):
        """Clear test users and their profiles from the database."""
        try:
            # Delete tokens and profiles for test users
            User.objects.filter(email__endswith='@example.com').delete()
            # Profiles are automatically deleted due to CASCADE
            logger.info("Database cleared of test users and profiles.")
        except Exception as e:
            logger.error(f"Database clear failed: {e}")
            raise

    def verify_profile(self, user_type, email):
        """Verify that a profile exists for the given user type and email."""
        try:
            user = User.objects.get(email=email)
            if user_type == "patient":
                return PatientProfile.objects.filter(user=user).exists()
            elif user_type == "student":
                return StudentProfile.objects.filter(user=user).exists()
            elif user_type == "doctor":
                return DoctorProfile.objects.filter(user=user).exists()
            return False
        except User.DoesNotExist:
            logger.error(f"User with email {email} not found for profile verification.")
            return False

    def test_register_patient_valid(self):
        """Test registering a patient with valid data."""
        data = {
            "email": f"patient_{self.timestamp}@example.com",
            "fullname": "John Doe",
            "phone": "1234567890",
            "password": "securepassword123",
            "user_type": "patient"
        }
        response = self.client.post(f"{self.base_url}register/", data, format='json')
        logger.info(f"Test Register Patient (Valid): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("user", response.data)
        self.assertIn("refresh", response.data)
        self.assertIn("access", response.data)
        self.assertTrue(self.verify_profile("patient", data["email"]))

    def test_register_patient_duplicate_email(self):
        """Test registering a patient with a duplicate email."""
        email = f"patient_{self.timestamp}@example.com"
        # Register first user
        data = {
            "email": email,
            "fullname": "John Doe",
            "phone": "1234567890",
            "password": "securepassword123",
            "user_type": "patient"
        }
        self.client.post(f"{self.base_url}register/", data, format='json')
        # Attempt to register with same email
        data["fullname"] = "Jane Doe"
        data["phone"] = "0987654321"
        response = self.client.post(f"{self.base_url}register/", data, format='json')
        logger.info(f"Test Register Patient (Duplicate Email): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)
        self.assertIn("Email is already in use", str(response.data["email"]))

    def test_register_patient_invalid_user_type(self):
        """Test registering a patient with an invalid user type."""
        data = {
            "email": f"invalid_{self.timestamp}@example.com",
            "fullname": "Invalid User",
            "phone": "1122334455",
            "password": "securepassword123",
            "user_type": "invalid"
        }
        response = self.client.post(f"{self.base_url}register/", data, format='json')
        logger.info(f"Test Register Patient (Invalid User Type): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("user_type", response.data)
        self.assertIn('"invalid" is not a valid choice', str(response.data["user_type"]))

    def test_register_student_valid(self):
        """Test registering a student with valid data."""
        data = {
            "email": f"student_{self.timestamp}@example.com",
            "fullname": "Jane Smith",
            "phone": "0987654321",
            "password": "securepassword123",
            "user_type": "student"
        }
        response = self.client.post(f"{self.base_url}register/", data, format='json')
        logger.info(f"Test Register Student (Valid): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("user", response.data)
        self.assertIn("refresh", response.data)
        self.assertIn("access", response.data)
        self.assertTrue(self.verify_profile("student", data["email"]))

    def test_register_doctor_valid(self):
        """Test registering a doctor with valid data."""
        data = {
            "email": f"doctor_{self.timestamp}@example.com",
            "fullname": "Alice Brown",
            "phone": "1122334455",
            "password": "securepassword123",
            "user_type": "doctor"
        }
        response = self.client.post(f"{self.base_url}register/", data, format='json')
        logger.info(f"Test Register Doctor (Valid): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("user", response.data)
        self.assertIn("refresh", response.data)
        self.assertIn("access", response.data)
        self.assertTrue(self.verify_profile("doctor", data["email"]))

    def test_login_patient_valid(self):
        """Test logging in a patient with valid credentials."""
        email = f"patient_{self.timestamp}@example.com"
        password = "securepassword123"
        # Register user first
        self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "John Doe",
            "phone": "1234567890",
            "password": password,
            "user_type": "patient"
        }, format='json')
        # Login
        response = self.client.post(f"{self.base_url}login/", {
            "email": email,
            "password": password
        }, format='json')
        logger.info(f"Test Login Patient (Valid): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("user", response.data)
        self.assertIn("refresh", response.data)
        self.assertIn("access", response.data)

    def test_login_student_valid(self):
        """Test logging in a student with valid credentials."""
        email = f"student_{self.timestamp}@example.com"
        password = "securepassword123"
        self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "Jane Smith",
            "phone": "0987654321",
            "password": password,
            "user_type": "student"
        }, format='json')
        response = self.client.post(f"{self.base_url}login/", {
            "email": email,
            "password": password
        }, format='json')
        logger.info(f"Test Login Student (Valid): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("user", response.data)
        self.assertIn("refresh", response.data)
        self.assertIn("access", response.data)

    def test_login_doctor_valid(self):
        """Test logging in a doctor with valid credentials."""
        email = f"doctor_{self.timestamp}@example.com"
        password = "securepassword123"
        self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "Alice Brown",
            "phone": "1122334455",
            "password": password,
            "user_type": "doctor"
        }, format='json')
        response = self.client.post(f"{self.base_url}login/", {
            "email": email,
            "password": password
        }, format='json')
        logger.info(f"Test Login Doctor (Valid): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("user", response.data)
        self.assertIn("refresh", response.data)
        self.assertIn("access", response.data)

    def test_login_invalid_email(self):
        """Test logging in with an invalid email."""
        response = self.client.post(f"{self.base_url}login/", {
            "email": f"nonexistent_{self.timestamp}@example.com",
            "password": "securepassword123"
        }, format='json')
        logger.info(f"Test Login (Invalid Email): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)
        self.assertIn("Invalid email or password", response.data["error"])

    def test_login_incorrect_password(self):
        """Test logging in with an incorrect password."""
        email = f"patient_{self.timestamp}@example.com"
        self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "John Doe",
            "phone": "1234567890",
            "password": "securepassword123",
            "user_type": "patient"
        }, format='json')
        response = self.client.post(f"{self.base_url}login/", {
            "email": email,
            "password": "wrongpassword"
        }, format='json')
        logger.info(f"Test Login (Incorrect Password): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)
        self.assertIn("Invalid email or password", response.data["error"])

    def test_get_patient_profile(self):
        """Test retrieving a patient profile."""
        email = f"patient_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "John Doe",
            "phone": "1234567890",
            "password": "securepassword123",
            "user_type": "patient"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        response = self.client.get(f"{self.base_url}profile/")
        logger.info(f"Test Get Patient Profile: Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("id", response.data)
        self.assertIn("user", response.data)
        self.assertIn("phone", response.data)

    def test_update_patient_profile(self):
        """Test updating a patient profile."""
        email = f"patient_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "John Doe",
            "phone": "1234567890",
            "password": "securepassword123",
            "user_type": "patient"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        update_data = {"phone": "9876543210", "gender": "male"}
        response = self.client.put(f"{self.base_url}profile/", update_data, format='json')
        logger.info(f"Test Update Patient Profile: Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["phone"], "9876543210")
        self.assertEqual(response.data["gender"], "male")

    def test_update_patient_profile_invalid(self):
        """Test updating a patient profile with invalid data."""
        email = f"patient_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "John Doe",
            "phone": "1234567890",
            "password": "securepassword123",
            "user_type": "patient"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        update_data = {"gender": "invalid_gender"}
        response = self.client.put(f"{self.base_url}profile/", update_data, format='json')
        logger.info(f"Test Update Patient Profile (Invalid): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("gender", response.data)
        self.assertIn("is not a valid choice", str(response.data["gender"]))

    def test_get_student_profile(self):
        """Test retrieving a student profile."""
        email = f"student_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "Jane Smith",
            "phone": "0987654321",
            "password": "securepassword123",
            "user_type": "student"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        response = self.client.get(f"{self.base_url}profile/")
        logger.info(f"Test Get Student Profile: Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("id", response.data)
        self.assertIn("user", response.data)
        self.assertIn("phone", response.data)
        self.assertIn("specialty", response.data)

    def test_update_student_profile(self):
        """Test updating a student profile."""
        email = f"student_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "Jane Smith",
            "phone": "0987654321",
            "password": "securepassword123",
            "user_type": "student"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        update_data = {"phone": "5432109876", "specialty": "orthodontics"}
        response = self.client.put(f"{self.base_url}profile/", update_data, format='json')
        logger.info(f"Test Update Student Profile: Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["phone"], "5432109876")
        self.assertEqual(response.data["specialty"], "orthodontics")

    def test_update_student_profile_invalid(self):
        """Test updating a student profile with invalid data."""
        email = f"student_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "Jane Smith",
            "phone": "0987654321",
            "password": "securepassword123",
            "user_type": "student"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        update_data = {"specialty": "invalid_specialty"}
        response = self.client.put(f"{self.base_url}profile/", update_data, format='json')
        logger.info(f"Test Update Student Profile (Invalid): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("specialty", response.data)
        self.assertIn("is not a valid choice", str(response.data["specialty"]))

    def test_get_doctor_profile(self):
        """Test retrieving a doctor profile."""
        email = f"doctor_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "Alice Brown",
            "phone": "1122334455",
            "password": "securepassword123",
            "user_type": "doctor"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        response = self.client.get(f"{self.base_url}profile/")
        logger.info(f"Test Get Doctor Profile: Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("id", response.data)
        self.assertIn("user", response.data)
        self.assertIn("phone", response.data)
        self.assertIn("specialty", response.data)

    def test_update_doctor_profile(self):
        """Test updating a doctor profile."""
        email = f"doctor_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "Alice Brown",
            "phone": "1122334455",
            "password": "securepassword123",
            "user_type": "doctor"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        update_data = {"phone": "3210987654", "specialty": "pediatrics"}
        response = self.client.put(f"{self.base_url}profile/", update_data, format='json')
        logger.info(f"Test Update Doctor Profile: Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["phone"], "3210987654")
        self.assertEqual(response.data["specialty"], "pediatrics")

    def test_update_doctor_profile_invalid(self):
        """Test updating a doctor profile with invalid data."""
        email = f"doctor_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "Alice Brown",
            "phone": "1122334455",
            "password": "securepassword123",
            "user_type": "doctor"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        update_data = {"specialty": "invalid_specialty"}
        response = self.client.put(f"{self.base_url}profile/", update_data, format='json')
        logger.info(f"Test Update Doctor Profile (Invalid): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("specialty", response.data)
        self.assertIn("is not a valid choice", str(response.data["specialty"]))

    def test_refresh_token(self):
        """Test refreshing a token."""
        email = f"patient_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "John Doe",
            "phone": "1234567890",
            "password": "securepassword123",
            "user_type": "patient"
        }, format='json')
        refresh_token = response.data["refresh"]
        response = self.client.post(f"{self.base_url}token/refresh/", {"refresh": refresh_token}, format='json')
        logger.info(f"Test Refresh Token: Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_logout_patient(self):
        """Test logging out a patient."""
        email = f"patient_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "John Doe",
            "phone": "1234567890",
            "password": "securepassword123",
            "user_type": "patient"
        }, format='json')
        access_token = response.data["access"]
        refresh_token = response.data["refresh"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        response = self.client.post(f"{self.base_url}logout/", {"refresh": refresh_token}, format='json')
        logger.info(f"Test Logout Patient: Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_205_RESET_CONTENT)
        self.assertIn("message", response.data)
        self.assertIn("Successfully logged out", response.data["message"])

    def test_logout_invalid_token(self):
        """Test logging out with an invalid refresh token."""
        email = f"patient_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "John Doe",
            "phone": "1234567890",
            "password": "securepassword123",
            "user_type": "patient"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        response = self.client.post(f"{self.base_url}logout/", {"refresh": "invalid_token"}, format='json')
        logger.info(f"Test Logout (Invalid Token): Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)
        self.assertIn("Invalid refresh token", response.data["error"])

    def test_delete_patient_account(self):
        """Test deleting a patient account."""
        email = f"patient_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "John Doe",
            "phone": "1234567890",
            "password": "securepassword123",
            "user_type": "patient"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        response = self.client.delete(f"{self.base_url}account/delete/")
        logger.info(f"Test Delete Patient Account: Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(User.objects.filter(email=email).exists())

    def test_delete_student_account(self):
        """Test deleting a student account."""
        email = f"student_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "Jane Smith",
            "phone": "0987654321",
            "password": "securepassword123",
            "user_type": "student"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        response = self.client.delete(f"{self.base_url}account/delete/")
        logger.info(f"Test Delete Student Account: Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(User.objects.filter(email=email).exists())

    def test_delete_doctor_account(self):
        """Test deleting a doctor account."""
        email = f"doctor_{self.timestamp}@example.com"
        response = self.client.post(f"{self.base_url}register/", {
            "email": email,
            "fullname": "Alice Brown",
            "phone": "1122334455",
            "password": "securepassword123",
            "user_type": "doctor"
        }, format='json')
        access_token = response.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        response = self.client.delete(f"{self.base_url}account/delete/")
        logger.info(f"Test Delete Doctor Account: Status={response.status_code}, Response={response.data}")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(User.objects.filter(email=email).exists())
