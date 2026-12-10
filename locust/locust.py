import random
import uuid

from locust import HttpUser, between, task


FIRST_NAMES = ("Ava", "Noah", "Mia", "Liam", "Sophia", "Ethan")
LAST_NAMES = ("Morgan", "Patel", "Kim", "Garcia", "Brown", "Chen")
DEPARTMENTS = (
    "Computer Science",
    "Engineering",
    "Mathematics",
    "Biology",
    "Business",
    "Psychology",
)


class StudentAPIUser(HttpUser):
    """Simulate a student API user with an independent set of test records."""

    host = "http://127.0.0.1:8000"
    wait_time = between(1, 3)

    def on_start(self):
        self.owned_students = {}

    def _student_payload(self, email=None):
        """Build a payload that satisfies the API's required student fields."""
        return {
            "first_name": random.choice(FIRST_NAMES),
            "last_name": random.choice(LAST_NAMES),
            "email": email or f"student-{uuid.uuid4().hex}@example.com",
            "age": random.randint(18, 30),
            "department": random.choice(DEPARTMENTS),
        }

    @staticmethod
    def _read_json(response, expected_status, expected_type, endpoint):
        """Validate a response's status and JSON type before using its body."""
        if response.status_code != expected_status:
            response.failure(
                f"{endpoint}: expected HTTP {expected_status}, "
                f"received HTTP {response.status_code}"
            )
            return None

        try:
            body = response.json()
        except ValueError:
            response.failure(f"{endpoint}: response was not valid JSON")
            return None

        if not isinstance(body, expected_type):
            response.failure(
                f"{endpoint}: expected a {expected_type.__name__} response"
            )
            return None
        return body

    def _owned_student_id(self):
        """Choose an ID created by this simulated user, if available."""
        if not self.owned_students:
            return None
        return random.choice(list(self.owned_students))

    @task(5)
    def list_students(self):
        """Browse the paginated student collection."""
        with self.client.get(
            "/students",
            params={"skip": 0, "limit": 100},
            name="/students",
            catch_response=True,
        ) as response:
            body = self._read_json(response, 200, list, "GET /students")
            if body is None:
                return
            if any(
                not isinstance(student, dict)
                or not isinstance(student.get("id"), int)
                for student in body
            ):
                response.failure(
                    "GET /students: response contained an invalid student"
                )

    @task(3)
    def get_student(self):
        """Retrieve one of this user's students when one has been created."""
        student_id = self._owned_student_id()
        if student_id is None:
            return

        with self.client.get(
            f"/students/{student_id}",
            name="/students/{student_id}",
            catch_response=True,
        ) as response:
            body = self._read_json(response, 200, dict, "GET /students/{student_id}")
            if body is None:
                if response.status_code == 404:
                    self.owned_students.pop(student_id, None)
                return
            if body.get("id") != student_id:
                response.failure(
                    "GET /students/{student_id}: returned the wrong student"
                )

    @task(2)
    def search_students(self):
        """Search names and departments; an empty result is a valid response."""
        query = random.choice(
            ("computer", "engineering", "science", "mathematics", "business")
        )
        with self.client.get(
            "/students/search",
            params={"q": query},
            name="/students/search",
            catch_response=True,
        ) as response:
            body = self._read_json(
                response, 200, list, "GET /students/search"
            )
            if body is not None and any(
                not isinstance(student, dict)
                or not isinstance(student.get("id"), int)
                for student in body
            ):
                response.failure(
                    "GET /students/search: response contained an invalid student"
                )

    @task(2)
    def create_student(self):
        """Create a student using a globally unique email address."""
        payload = self._student_payload()
        with self.client.post(
            "/students",
            json=payload,
            name="/students",
            catch_response=True,
        ) as response:
            body = self._read_json(response, 201, dict, "POST /students")
            if body is None:
                return
            student_id = body.get("id")
            if not isinstance(student_id, int):
                response.failure(
                    "POST /students: response did not contain an integer ID"
                )
                return
            self.owned_students[student_id] = body

    @task(1)
    def update_student(self):
        """Replace one of this user's students using the API's full PUT schema."""
        student_id = self._owned_student_id()
        if student_id is None:
            return

        existing_student = self.owned_students[student_id]
        payload = self._student_payload(email=existing_student["email"])
        with self.client.put(
            f"/students/{student_id}",
            json=payload,
            name="/students/{student_id}",
            catch_response=True,
        ) as response:
            body = self._read_json(
                response, 200, dict, "PUT /students/{student_id}"
            )
            if body is None:
                if response.status_code == 404:
                    self.owned_students.pop(student_id, None)
                return
            if body.get("id") != student_id:
                response.failure(
                    "PUT /students/{student_id}: returned the wrong student"
                )
                return
            self.owned_students[student_id] = body

    @task(1)
    def delete_student(self):
        """Delete only a student created by this simulated user."""
        student_id = self._owned_student_id()
        if student_id is None:
            return

        with self.client.delete(
            f"/students/{student_id}",
            name="/students/{student_id}",
            catch_response=True,
        ) as response:
            body = self._read_json(
                response, 200, dict, "DELETE /students/{student_id}"
            )
            if body is None:
                if response.status_code == 404:
                    self.owned_students.pop(student_id, None)
                return
            deleted_student = body.get("deleted_student")
            if (
                not isinstance(deleted_student, dict)
                or deleted_student.get("id") != student_id
            ):
                response.failure(
                    "DELETE /students/{student_id}: invalid deletion response"
                )
                return
            self.owned_students.pop(student_id, None)