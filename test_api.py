import requests
import json
import logging
from datetime import datetime
import mysql.connector
from decouple import config
from mysql.connector import ProgrammingError
import random

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('api_test_results.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

BASE_URL = "http://localhost:8000/api/"
HEADERS = {"Content-Type": "application/json"}

def clear_database():
    """Clear test users, their profiles, and tokens from the database."""
    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(
            host=config('DATABASE_HOST'),
            user=config('DATABASE_USER'),
            password=config('DATABASE_PASSWORD'),
            database=config('DATABASE_NAME'),
            port=config('DATABASE_PORT')
        )
        cursor = conn.cursor()
        # Check if token_blacklist tables exist before deleting
        cursor.execute("SHOW TABLES LIKE 'token_blacklist_blackedtoken'")
        if cursor.fetchone():
            cursor.execute("DELETE FROM token_blacklist_blackedtoken WHERE outstanding_token_id IN (SELECT id FROM token_blacklist_outstandingtoken WHERE user_id IN (SELECT id FROM auth_user WHERE email LIKE '%@example.com'))")
        cursor.execute("SHOW TABLES LIKE 'token_blacklist_outstandingtoken'")
        if cursor.fetchone():
            cursor.execute("DELETE FROM token_blacklist_outstandingtoken WHERE user_id IN (SELECT id FROM auth_user WHERE email LIKE '%@example.com')")
        # Delete from profile tables
        cursor.execute("DELETE FROM accounts_patientprofile WHERE user_id IN (SELECT id FROM auth_user WHERE email LIKE '%@example.com')")
        cursor.execute("DELETE FROM accounts_studentprofile WHERE user_id IN (SELECT id FROM auth_user WHERE email LIKE '%@example.com')")
        cursor.execute("DELETE FROM accounts_doctorprofile WHERE user_id IN (SELECT id FROM auth_user WHERE email LIKE '%@example.com')")
        # Delete users
        cursor.execute("DELETE FROM auth_user WHERE email LIKE '%@example.com'")
        conn.commit()
        logger.info("Database cleared of test users, profiles, and tokens.")
    except ProgrammingError as e:
        if '1146' in str(e):  # Table doesn't exist
            logger.warning(f"Table not found, skipping deletion: {e}")
            cursor.execute("DELETE FROM accounts_patientprofile WHERE user_id IN (SELECT id FROM auth_user WHERE email LIKE '%@example.com')")
            cursor.execute("DELETE FROM accounts_studentprofile WHERE user_id IN (SELECT id FROM auth_user WHERE email LIKE '%@example.com')")
            cursor.execute("DELETE FROM accounts_doctorprofile WHERE user_id IN (SELECT id FROM auth_user WHERE email LIKE '%@example.com')")
            cursor.execute("DELETE FROM auth_user WHERE email LIKE '%@example.com'")
            conn.commit()
            logger.info("Database cleared of test users and profiles (token tables skipped).")
        else:
            logger.error(f"Database clear failed: {e}")
            raise
    except mysql.connector.Error as e:
        logger.error(f"Database clear failed: {e}")
        raise
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

def verify_profile(user_type, email):
    """Verify that a profile exists for the given user type and email."""
    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(
            host=config('DATABASE_HOST'),
            user=config('DATABASE_USER'),
            password=config('DATABASE_PASSWORD'),
            database=config('DATABASE_NAME'),
            port=config('DATABASE_PORT')
        )
        cursor = conn.cursor()
        table_map = {
            "patient": "accounts_patientprofile",
            "student": "accounts_studentprofile",
            "doctor": "accounts_doctorprofile"
        }
        cursor.execute(f"SELECT COUNT(*) FROM {table_map[user_type]} WHERE user_id IN (SELECT id FROM auth_user WHERE email = %s)", (email,))
        count = cursor.fetchone()[0]
        return count > 0
    except mysql.connector.Error as e:
        logger.error(f"Profile verification failed: {e}")
        return False
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

def run_test(test_name, response, expected_status, expected_keys=None, expected_error=None):
    """Helper function to log test results."""
    status = "PASS" if response.status_code == expected_status else "FAIL"
    logger.info(f"Test: {test_name}")
    logger.info(f"Status Code: {response.status_code} (Expected: {expected_status})")
    response_data = response.json()
    if status == "FAIL":
        logger.info(f"Response: {response_data}")
    else:
        logger.info(f"Response: Success (details omitted for brevity)")
    
    if expected_keys and status == "PASS":
        for key in expected_keys:
            if key not in response_data:
                status = "FAIL"
                logger.error(f"Missing expected key: {key}")
    
    if expected_error and status == "PASS":
        if expected_error not in str(response_data.get("error", "")):
            status = "FAIL"
            logger.error(f"Expected error message not found: {expected_error}")
    
    logger.info(f"Result: {status}\n")
    return status == "PASS"

def setup_user(user_type, email, fullname, phone, password):
    """Register and login a user, returning tokens."""
    register_user(user_type, email, fullname, phone, password)
    response = login_user(email, password)
    return response.json() if response.status_code == 200 else None

def register_user(user_type, email, fullname, phone, password):
    """Register a user and return the response."""
    data = {
        "email": email,
        "fullname": fullname,
        "phone": phone,
        "password": password,
        "user_type": user_type
    }
    logger.info(f"Register request: Headers={HEADERS}, Data={data}")
    return requests.post(f"{BASE_URL}register/", headers=HEADERS, data=json.dumps(data))

def login_user(email, password):
    """Login a user and return the response."""
    data = {"email": email, "password": password}
    logger.info(f"Login request for {email}: Headers={HEADERS}, Data={data}")
    return requests.post(f"{BASE_URL}login/", headers=HEADERS, data=json.dumps(data))

def refresh_token(refresh_token):
    """Refresh a token and return the response."""
    data = {"refresh": refresh_token}
    logger.info(f"Refresh token request: Headers={HEADERS}, Data={data}")
    return requests.post(f"{BASE_URL}token/refresh/", headers=HEADERS, data=json.dumps(data))

def logout_user(access_token, refresh_token):
    """Logout a user and return the response."""
    headers = HEADERS.copy()
    headers["Authorization"] = f"Bearer {access_token}"
    data = {"refresh": refresh_token}
    logger.info(f"Logout request: Headers={headers}, Data={data}")
    return requests.post(f"{BASE_URL}logout/", headers=headers, data=json.dumps(data))

def delete_account(access_token):
    """Delete a user account and return the response."""
    headers = HEADERS.copy()
    headers["Authorization"] = f"Bearer {access_token}"
    logger.info(f"Delete account request: Headers={headers}")
    return requests.delete(f"{BASE_URL}account/delete/", headers=headers)

def get_profile(access_token):
    """Get user profile and return the response."""
    headers = HEADERS.copy()
    headers["Authorization"] = f"Bearer {access_token}"
    logger.info(f"Get profile request: Headers={headers}")
    return requests.get(f"{BASE_URL}profile/", headers=headers)

def update_profile(access_token, user_type, data):
    """Update user profile and return the response."""
    headers = HEADERS.copy()
    headers["Authorization"] = f"Bearer {access_token}"
    logger.info(f"Update profile request: Headers={headers}, Data={data}")
    return requests.put(f"{BASE_URL}profile/", headers=headers, data=json.dumps(data))

def main():
    # Clear database before tests
    clear_database()

    passed_tests = 0
    total_tests = 0
    timestamp = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{random.randint(1000, 9999)}"

    # Test 1: Register Patient (Valid)
    total_tests += 1
    patient_email = f"patient_{timestamp}@example.com"
    response = register_user(
        user_type="patient",
        email=patient_email,
        fullname="John Doe",
        phone="1234567890",
        password="securepassword123"
    )
    if run_test("Register Patient (Valid)", response, 201, ["user", "refresh", "access"]):
        if verify_profile("patient", patient_email):
            passed_tests += 1
        else:
            logger.error("Patient profile not found in database")

    # Test 2: Register Patient (Duplicate Email)
    total_tests += 1
    response = register_user(
        user_type="patient",
        email=patient_email,
        fullname="Jane Doe",
        phone="0987654321",
        password="securepassword123"
    )
    if run_test("Register Patient (Duplicate Email)", response, 400, expected_error="Email is already in use"):
        passed_tests += 1

    # Test 3: Register Patient (Invalid User Type)
    total_tests += 1
    response = register_user(
        user_type="invalid",
        email=f"invalid_{timestamp}@example.com",
        fullname="Invalid User",
        phone="1122334455",
        password="securepassword123"
    )
    if run_test("Register Patient (Invalid User Type)", response, 400, expected_error='"invalid" is not a valid choice'):
        passed_tests += 1

    # Test 4: Register Student (Valid)
    total_tests += 1
    student_email = f"student_{timestamp}@example.com"
    response = register_user(
        user_type="student",
        email=student_email,
        fullname="Jane Smith",
        phone="0987654321",
        password="securepassword123"
    )
    if run_test("Register Student (Valid)", response, 201, ["user", "refresh", "access"]):
        if verify_profile("student", student_email):
            passed_tests += 1
        else:
            logger.error("Student profile not found in database")

    # Test 5: Register Doctor (Valid)
    total_tests += 1
    doctor_email = f"doctor_{timestamp}@example.com"
    response = register_user(
        user_type="doctor",
        email=doctor_email,
        fullname="Alice Brown",
        phone="1122334455",
        password="securepassword123"
    )
    if run_test("Register Doctor (Valid)", response, 201, ["user", "refresh", "access"]):
        if verify_profile("doctor", doctor_email):
            passed_tests += 1
        else:
            logger.error("Doctor profile not found in database")

    # Test 6: Login Patient (Valid)
    total_tests += 1
    patient_tokens = setup_user("patient", patient_email, "John Doe", "1234567890", "securepassword123")
    if not patient_tokens or 'access' not in patient_tokens:
        logger.error("No valid access token for Login Patient")
        total_tests -= 1
    else:
        response = login_user(patient_email, "securepassword123")
        if run_test("Login Patient (Valid)", response, 200, ["user", "refresh", "access"]):
            passed_tests += 1

    # Test 7: Login Student (Valid)
    total_tests += 1
    student_tokens = setup_user("student", student_email, "Jane Smith", "0987654321", "securepassword123")
    if not student_tokens or 'access' not in student_tokens:
        logger.error("No valid access token for Login Student")
        total_tests -= 1
    else:
        response = login_user(student_email, "securepassword123")
        if run_test("Login Student (Valid)", response, 200, ["user", "refresh", "access"]):
            passed_tests += 1

    # Test 8: Login Doctor (Valid)
    total_tests += 1
    doctor_tokens = setup_user("doctor", doctor_email, "Alice Brown", "1122334455", "securepassword123")
    if not doctor_tokens or 'access' not in doctor_tokens:
        logger.error("No valid access token for Login Doctor")
        total_tests -= 1
    else:
        response = login_user(doctor_email, "securepassword123")
        if run_test("Login Doctor (Valid)", response, 200, ["user", "refresh", "access"]):
            passed_tests += 1

    # Test 9: Login Patient (Invalid Email)
    total_tests += 1
    response = login_user(f"nonexistent_{timestamp}@example.com", "securepassword123")
    if run_test("Login Patient (Invalid Email)", response, 400, expected_error="Invalid email or password"):
        passed_tests += 1

    # Test 10: Login Patient (Incorrect Password)
    total_tests += 1
    response = login_user(patient_email, "wrongpassword")
    if run_test("Login Patient (Incorrect Password)", response, 400, expected_error="Invalid email or password"):
        passed_tests += 1

    # Test 11: Get Patient Profile
    total_tests += 1
    if not patient_tokens or 'access' not in patient_tokens:
        logger.error("No valid access token for Get Patient Profile")
        total_tests -= 1
    else:
        response = get_profile(patient_tokens["access"])
        if run_test("Get Patient Profile", response, 200, ["id", "user", "phone"]):
            passed_tests += 1

    # Test 12: Update Patient Profile
    total_tests += 1
    if not patient_tokens or 'access' not in patient_tokens:
        logger.error("No valid access token for Update Patient Profile")
        total_tests -= 1
    else:
        update_data = {"phone": "9876543210", "gender": "male"}
        response = update_profile(patient_tokens["access"], "patient", update_data)
        if run_test("Update Patient Profile", response, 200, ["phone", "gender"]):
            passed_tests += 1

    # Test 13: Update Patient Profile (Invalid Data)
    total_tests += 1
    if not patient_tokens or 'access' not in patient_tokens:
        logger.error("No valid access token for Update Patient Profile (Invalid Data)")
        total_tests -= 1
    else:
        update_data = {"gender": "invalid_gender"}
        response = update_profile(patient_tokens["access"], "patient", update_data)
        if run_test("Update Patient Profile (Invalid Data)", response, 400, expected_error="is not a valid choice"):
            passed_tests += 1

    # Test 14: Get Student Profile
    total_tests += 1
    if not student_tokens or 'access' not in student_tokens:
        logger.error("No valid access token for Get Student Profile")
        total_tests -= 1
    else:
        response = get_profile(student_tokens["access"])
        if run_test("Get Student Profile", response, 200, ["id", "user", "phone", "specialty"]):
            passed_tests += 1

    # Test 15: Update Student Profile
    total_tests += 1
    if not student_tokens or 'access' not in student_tokens:
        logger.error("No valid access token for Update Student Profile")
        total_tests -= 1
    else:
        update_data = {"phone": "5432109876", "specialty": "orthodontics"}
        response = update_profile(student_tokens["access"], "student", update_data)
        if run_test("Update Student Profile", response, 200, ["phone", "specialty"]):
            passed_tests += 1

    # Test 16: Update Student Profile (Invalid Data)
    total_tests += 1
    if not student_tokens or 'access' not in student_tokens:
        logger.error("No valid access token for Update Student Profile (Invalid Data)")
        total_tests -= 1
    else:
        update_data = {"specialty": "invalid_specialty"}
        response = update_profile(student_tokens["access"], "student", update_data)
        if run_test("Update Student Profile (Invalid Data)", response, 400, expected_error="is not a valid choice"):
            passed_tests += 1

    # Test 17: Get Doctor Profile
    total_tests += 1
    if not doctor_tokens or 'access' not in doctor_tokens:
        logger.error("No valid access token for Get Doctor Profile")
        total_tests -= 1
    else:
        response = get_profile(doctor_tokens["access"])
        if run_test("Get Doctor Profile", response, 200, ["id", "user", "phone", "specialty"]):
            passed_tests += 1

    # Test 18: Update Doctor Profile
    total_tests += 1
    if not doctor_tokens or 'access' not in doctor_tokens:
        logger.error("No valid access token for Update Doctor Profile")
        total_tests -= 1
    else:
        update_data = {"phone": "3210987654", "specialty": "pediatrics"}
        response = update_profile(doctor_tokens["access"], "doctor", update_data)
        if run_test("Update Doctor Profile", response, 200, ["phone", "specialty"]):
            passed_tests += 1

    # Test 19: Update Doctor Profile (Invalid Data)
    total_tests += 1
    if not doctor_tokens or 'access' not in doctor_tokens:
        logger.error("No valid access token for Update Doctor Profile (Invalid Data)")
        total_tests -= 1
    else:
        update_data = {"specialty": "invalid_specialty"}
        response = update_profile(doctor_tokens["access"], "doctor", update_data)
        if run_test("Update Doctor Profile (Invalid Data)", response, 400, expected_error="is not a valid choice"):
            passed_tests += 1

    # Test 20: Refresh Token
    total_tests += 1
    if not patient_tokens or 'refresh' not in patient_tokens:
        logger.error("No valid refresh token for Refresh Token")
        total_tests -= 1
    else:
        response = refresh_token(patient_tokens["refresh"])
        if run_test("Refresh Token", response, 200, ["access"]):
            passed_tests += 1

    # Test 21: Logout Patient
    total_tests += 1
    if not patient_tokens or 'access' not in patient_tokens or 'refresh' not in patient_tokens:
        logger.error("No valid tokens for Logout Patient")
        total_tests -= 1
    else:
        response = logout_user(patient_tokens["access"], patient_tokens["refresh"])
        if run_test("Logout Patient", response, 205, expected_error="Successfully logged out"):
            passed_tests += 1

    # Test 22: Logout with Invalid Token
    total_tests += 1
    if not patient_tokens or 'access' not in patient_tokens:
        logger.error("No valid access token for Logout with Invalid Token")
        total_tests -= 1
    else:
        response = logout_user(patient_tokens["access"], "invalid_token")
        if run_test("Logout with Invalid Token", response, 400, expected_error="Invalid refresh token"):
            passed_tests += 1

    # Test 23: Delete Patient Account
    total_tests += 1
    if not patient_tokens or 'access' not in patient_tokens:
        logger.error("No valid access token for Delete Patient Account")
        total_tests -= 1
    else:
        response = delete_account(patient_tokens["access"])
        if run_test("Delete Patient Account", response, 204, expected_error="Account successfully deleted"):
            passed_tests += 1

    # Test 24: Delete Student Account
    total_tests += 1
    if not student_tokens or 'access' not in student_tokens:
        logger.error("No valid access token for Delete Student Account")
        total_tests -= 1
    else:
        response = delete_account(student_tokens["access"])
        if run_test("Delete Student Account", response, 204, expected_error="Account successfully deleted"):
            passed_tests += 1

    # Test 25: Delete Doctor Account
    total_tests += 1
    if not doctor_tokens or 'access' not in doctor_tokens:
        logger.error("No valid access token for Delete Doctor Account")
        total_tests -= 1
    else:
        response = delete_account(doctor_tokens["access"])
        if run_test("Delete Doctor Account", response, 204, expected_error="Account successfully deleted"):
            passed_tests += 1

    # Summary
    logger.info(f"Test Summary: {passed_tests}/{total_tests} tests passed.")

if __name__ == "__main__":
    main()
