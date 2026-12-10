from typing import Dict, List

from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator


app = FastAPI(
    title="Student Management API",
    description="REST API for creating and managing university students.",
    version="1.0.0",
)

students: Dict[int, dict] = {}
next_student_id = 1


class StudentCreate(BaseModel):
    first_name: str = Field(min_length=1)
    last_name: str = Field(min_length=1)
    email: str
    age: int = Field(gt=0)
    department: str = Field(min_length=1)

    @field_validator("first_name", "last_name", "department")
    @classmethod
    def validate_text_fields(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be empty")
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value or "." not in value.rsplit("@", 1)[-1]:
            raise ValueError("invalid email format")
        if any(character.isspace() for character in value):
            raise ValueError("invalid email format")
        local, domain = value.rsplit("@", 1)
        if not local or not domain or "." not in domain:
            raise ValueError("invalid email format")
        return value


class StudentResponse(StudentCreate):
    id: int


class StudentUpdate(StudentCreate):
    pass


class DeleteResponse(BaseModel):
    message: str
    deleted_student: StudentResponse


def find_student_by_email(email: str, excluded_id: int | None = None) -> dict | None:
    for student_id, student in students.items():
        if student_id != excluded_id and student["email"].lower() == email.lower():
            return student
    return None


@app.get("/", tags=["General"], summary="Get API information")
def get_api_info() -> dict:
    """Return the API name, description, and version."""
    return {
        "name": app.title,
        "description": app.description,
        "version": app.version,
    }


@app.get("/health", tags=["General"], summary="Check API health")
def health_check() -> dict:
    """Return a simple health status for the API."""
    return {"status": "healthy"}


@app.post(
    "/students",
    response_model=StudentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Students"],
    summary="Create a student",
)
def create_student(student: StudentCreate) -> dict:
    """Create a student with a unique integer ID."""
    if find_student_by_email(student.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this email already exists.",
        )

    global next_student_id
    student_data = {"id": next_student_id, **student.model_dump()}
    students[next_student_id] = student_data
    next_student_id += 1
    return student_data


@app.get(
    "/students",
    response_model=List[StudentResponse],
    tags=["Students"],
    summary="List students",
)
def list_students(
    skip: int = Query(default=0, ge=0, description="Number of students to skip"),
    limit: int = Query(default=100, ge=0, description="Maximum number of students to return"),
) -> List[dict]:
    """Return all students, optionally using pagination."""
    student_list = list(students.values())
    return student_list[skip : skip + limit]


@app.get(
    "/students/search",
    response_model=List[StudentResponse],
    tags=["Students"],
    summary="Search students",
)
def search_students(
    q: str = Query(..., min_length=1, description="First name, last name, or department"),
) -> List[dict]:
    """Search students case-insensitively by name or department."""
    search_text = q.strip().lower()
    if not search_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Search query must not be empty.",
        )

    return [
        student
        for student in students.values()
        if search_text in student["first_name"].lower()
        or search_text in student["last_name"].lower()
        or search_text in student["department"].lower()
    ]


@app.get(
    "/students/{student_id}",
    response_model=StudentResponse,
    tags=["Students"],
    summary="Get a student",
)
def get_student(student_id: int) -> dict:
    """Return one student by ID."""
    student = students.get(student_id)
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )
    return student


@app.put(
    "/students/{student_id}",
    response_model=StudentResponse,
    tags=["Students"],
    summary="Update a student",
)
def update_student(student_id: int, student: StudentUpdate) -> dict:
    """Replace an existing student's information."""
    if student_id not in students:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )
    if find_student_by_email(student.email, excluded_id=student_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this email already exists.",
        )

    updated_student = {"id": student_id, **student.model_dump()}
    students[student_id] = updated_student
    return updated_student


@app.delete(
    "/students/{student_id}",
    response_model=DeleteResponse,
    tags=["Students"],
    summary="Delete a student",
)
def delete_student(student_id: int) -> dict:
    """Delete an existing student."""
    student = students.pop(student_id, None)
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )
    return {
        "message": "Student deleted successfully.",
        "deleted_student": student,
    }