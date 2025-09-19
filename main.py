# main.py
from fastapi import FastAPI, Depends, HTTPException, Request, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import create_engine, Column, Integer, String, DateTime, ForeignKey, func
from sqlalchemy.orm import sessionmaker, Session, relationship
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.exc import IntegrityError
from datetime import datetime
from typing import List
import bcrypt
import os

from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware

# --- Database Setup ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "attendance.db")
SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# --- Pydantic Models ---
class StudentCreate(BaseModel):
    username: str
    password: str
    semester: int

class TeacherCreate(BaseModel):
    username: str
    password: str

class ClassCreate(BaseModel):
    semester: int
    subject: str
    start_time: datetime
    duration_minutes: int

class AttendanceRecord(BaseModel):
    student_id: int
    status: str

class AttendanceSubmit(BaseModel):
    class_id: int
    records: List[AttendanceRecord]

# --- SQLAlchemy Models ---
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    password_hash = Column(String)
    role = Column(String)

class Student(Base):
    __tablename__ = "students"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    semester = Column(Integer)
    user = relationship("User", back_populates="student_details")

class Teacher(Base):
    __tablename__ = "teachers"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    user = relationship("User", back_populates="teacher_details")

User.student_details = relationship("Student", uselist=False, back_populates="user")
User.teacher_details = relationship("Teacher", uselist=False, back_populates="user")

class Class(Base):
    __tablename__ = "classes"
    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("teachers.id"))
    semester = Column(Integer)
    subject = Column(String)
    start_time = Column(DateTime)
    duration_minutes = Column(Integer)
    teacher = relationship("Teacher")

class Attendance(Base):
    __tablename__ = "attendance"
    id = Column(Integer, primary_key=True, index=True)
    class_id = Column(Integer, ForeignKey("classes.id"))
    student_id = Column(Integer, ForeignKey("students.id"))
    status = Column(String)
    timestamp = Column(DateTime, default=datetime.utcnow)
    class_ = relationship("Class")
    student = relationship("Student")

# --- App Initialization ---
app = FastAPI()
templates = Jinja2Templates(directory="templates")
app.add_middleware(SessionMiddleware, secret_key="a_very_secret_key")

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": f"An unexpected error occurred: {exc}"},
    )

@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)
    create_initial_data()

# --- Initial Data Setup (with corrected credentials) ---
def create_initial_data():
    db = SessionLocal()
    try:
        # Admin
        if not db.query(User).filter(User.username == "admin").first():
            hashed_password = bcrypt.hashpw("admin123".encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            db.add(User(username="admin", password_hash=hashed_password, role="admin"))
            print("Admin user created.")

        # Teacher (Corrected Credentials)
        if not db.query(User).filter(User.username == "teacher").first():
            hashed_password = bcrypt.hashpw("12tec".encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            teacher_user = User(username="teacher", password_hash=hashed_password, role="teacher")
            db.add(teacher_user)
            db.flush()
            db.add(Teacher(user_id=teacher_user.id))
            print("Teacher user created.")

        # Student (Corrected Credentials)
        if not db.query(User).filter(User.username == "std").first():
            hashed_password = bcrypt.hashpw("12std".encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            student_user = User(username="std", password_hash=hashed_password, role="student")
            db.add(student_user)
            db.flush()
            db.add(Student(user_id=student_user.id, semester=1))
            print("Student user created.")
        
        db.commit()

        # Add classes for the teacher
        teacher_user = db.query(User).filter(User.username == "teacher").first()
        if teacher_user and teacher_user.teacher_details:
             teacher_id = teacher_user.teacher_details.id
             if db.query(Class).filter(Class.teacher_id == teacher_id).count() == 0:
                db.add(Class(teacher_id=teacher_id, semester=1, subject="Mathematics", start_time=datetime.now(), duration_minutes=60))
                db.add(Class(teacher_id=teacher_id, semester=3, subject="Database Systems", start_time=datetime.now(), duration_minutes=90))
                print("Initial classes created.")
                db.commit()

    except IntegrityError:
        db.rollback()
    finally:
        db.close()

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

# --- Page Rendering Routes ---
@app.get("/", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.get("/admin", response_class=HTMLResponse)
async def admin_dashboard(request: Request):
    user = request.session.get("user")
    if not user or user.get("role") != "admin":
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse("admin_dashboard.html", {"request": request, "user": user})

@app.get("/teacher", response_class=HTMLResponse)
async def teacher_dashboard(request: Request, db: Session = Depends(get_db)):
    user_info = request.session.get("user")
    if not user_info or user_info.get("role") != "teacher":
        return RedirectResponse("/", status_code=303)
    teacher = db.query(Teacher).filter(Teacher.user_id == user_info["id"]).first()
    if not teacher: raise HTTPException(status_code=404, detail="Teacher details not found.")
    user_data = {"id": user_info["id"], "name": user_info["name"], "role": user_info["role"], "details_id": teacher.id}
    return templates.TemplateResponse("teacher_dashboard.html", {"request": request, "user": user_data})

@app.get("/student", response_class=HTMLResponse)
async def student_dashboard(request: Request, db: Session = Depends(get_db)):
    user_info = request.session.get("user")
    if not user_info or user_info.get("role") != "student":
        return RedirectResponse("/", status_code=303)
    student = db.query(Student).filter(Student.user_id == user_info["id"]).first()
    if not student: raise HTTPException(status_code=404, detail="Student details not found.")
    user_data = {"id": user_info["id"], "name": user_info["name"], "role": user_info["role"], "details_id": student.id}
    return templates.TemplateResponse("student_dashboard.html", {"request": request, "user": user_data})

# --- Authentication API ---
@app.post("/login")
async def login_submit(request: Request, username: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == username).first()
    if user and bcrypt.checkpw(password.encode('utf-8'), user.password_hash.encode('utf-8')):
        request.session["user"] = {"id": user.id, "name": user.username, "role": user.role}
        if user.role == "admin": return RedirectResponse("/admin", status_code=303)
        if user.role == "teacher": return RedirectResponse("/teacher", status_code=303)
        if user.role == "student": return RedirectResponse("/student", status_code=303)
    return templates.TemplateResponse("login.html", {"request": request, "error": "Invalid credentials"})

@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", status_code=303)

# --- Admin API Endpoints (with restored logic) ---
@app.get("/api/admin/students")
def get_students(db: Session = Depends(get_db)):
    students = db.query(Student).join(User).all()
    return [{"id": s.id, "name": s.user.username, "semester": s.semester} for s in students]

@app.post("/api/admin/students")
def api_add_student(student_data: StudentCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == student_data.username).first():
        raise HTTPException(status_code=400, detail="Username already exists.")
    hashed_password = bcrypt.hashpw(student_data.password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    new_user = User(username=student_data.username, password_hash=hashed_password, role="student")
    db.add(new_user); db.flush()
    new_student = Student(user_id=new_user.id, semester=student_data.semester)
    db.add(new_student); db.commit()
    return {"message": "Student added successfully", "student": {"id": new_student.id, "name": new_user.username, "semester": new_student.semester}}

@app.delete("/api/admin/students/{student_id}")
def api_delete_student(student_id: int, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student: raise HTTPException(status_code=404, detail="Student not found")
    user = db.query(User).filter(User.id == student.user_id).first()
    db.delete(student)
    if user: db.delete(user)
    db.commit()
    return {"message": "Student deleted successfully"}

@app.get("/api/admin/teachers")
def get_teachers(db: Session = Depends(get_db)):
    teachers = db.query(Teacher).join(User).all()
    return [{"id": t.id, "name": t.user.username} for t in teachers]

@app.post("/api/admin/teachers")
def api_add_teacher(teacher_data: TeacherCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == teacher_data.username).first():
        raise HTTPException(status_code=400, detail="Username already exists.")
    hashed_password = bcrypt.hashpw(teacher_data.password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    new_user = User(username=teacher_data.username, password_hash=hashed_password, role="teacher")
    db.add(new_user); db.flush()
    new_teacher = Teacher(user_id=new_user.id)
    db.add(new_teacher); db.commit()
    return {"message": "Teacher added successfully", "teacher": {"id": new_teacher.id, "name": new_user.username}}

@app.delete("/api/admin/teachers/{teacher_id}")
def api_delete_teacher(teacher_id: int, db: Session = Depends(get_db)):
    teacher = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if not teacher: raise HTTPException(status_code=404, detail="Teacher not found")
    user = db.query(User).filter(User.id == teacher.user_id).first()
    db.delete(teacher)
    if user: db.delete(user)
    db.commit()
    return {"message": "Teacher deleted successfully"}

@app.get("/api/admin/attendance-stats")
def get_attendance_stats(db: Session = Depends(get_db)):
    stats = []
    for sem in range(1, 7):
        total_classes = db.query(Class).filter(Class.semester == sem).count()
        if total_classes > 0:
            present_count = db.query(Attendance).join(Class).filter(Class.semester == sem, Attendance.status == "present").count()
            total_students_in_sem = db.query(Student).filter(Student.semester == sem).count()
            possible_attendances = total_classes * total_students_in_sem
            percentage = round((present_count / possible_attendances) * 100, 2) if possible_attendances > 0 else 0
            stats.append({"semester": sem, "total_classes": total_classes, "percentage": percentage})
    return stats

# --- Teacher API Endpoints ---
@app.get("/api/teacher/{teacher_id}/classes")
def get_teacher_classes(teacher_id: int, db: Session = Depends(get_db)):
    return db.query(Class).filter(Class.teacher_id == teacher_id).all()

@app.post("/api/teacher/{teacher_id}/classes")
def api_create_class(teacher_id: int, class_data: ClassCreate, db: Session = Depends(get_db)):
    new_class = Class(teacher_id=teacher_id, **class_data.dict())
    db.add(new_class); db.commit(); db.refresh(new_class)
    return new_class

@app.get("/api/students-by-sem/{semester}")
def get_students_by_semester(semester: int, db: Session = Depends(get_db)):
    students = db.query(Student).filter(Student.semester == semester).join(User).all()
    return [{"id": s.id, "name": s.user.username} for s in students]

@app.post("/api/teacher/attendance")
def api_submit_attendance(attendance_data: AttendanceSubmit, db: Session = Depends(get_db)):
    for record in attendance_data.records:
        db.add(Attendance(class_id=attendance_data.class_id, student_id=record.student_id, status=record.status))
    db.commit()
    return {"message": "Attendance submitted successfully"}

# --- Student API Endpoints ---
@app.get("/api/student/{student_id}/attendance")
async def get_student_attendance_report(student_id: int, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student: raise HTTPException(status_code=404, detail="Student not found")
    subjects = [row[0] for row in db.query(Class.subject).filter(Class.semester == student.semester).distinct().all()]
    report = []
    for subject in subjects:
        total_classes = db.query(Class).filter(Class.semester == student.semester, Class.subject == subject).count()
        if total_classes > 0:
            attended = db.query(Attendance).join(Class).filter(Class.subject == subject, Attendance.student_id == student_id, Attendance.status == "present").count()
            percentage = round((attended / total_classes) * 100, 2)
            report.append({"subject": subject, "semester": student.semester, "attended": attended, "total_classes": total_classes, "percentage": percentage})
    return report

