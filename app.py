from __future__ import annotations

import os
import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, url_for
from werkzeug.utils import secure_filename

from config import Config
from db import get_connection


load_dotenv()


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = Config.SECRET_KEY
    app.config["UPLOAD_FOLDER"] = Config.UPLOAD_FOLDER
    app.config["MAX_CONTENT_LENGTH"] = Config.MAX_CONTENT_LENGTH

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    return app


app = create_app()


def allowed_file(filename: str) -> bool:
    if not filename:
        return False
    ext = filename.rsplit(".", 1)[-1].lower()
    return ext in Config.ALLOWED_EXTENSIONS


def save_upload(file_storage, *, student_code: str, doc_type: str) -> str:
    """
    Saves an uploaded file and returns the stored filename (not full path).
    """
    if not file_storage or not file_storage.filename:
        return None

    if not allowed_file(file_storage.filename):
        raise ValueError(f"Invalid file type for {doc_type}.")

    ext = file_storage.filename.rsplit(".", 1)[-1].lower()
    safe_name = secure_filename(file_storage.filename.rsplit(".", 1)[0])[:50]
    new_name = f"{student_code}_{doc_type}_{safe_name}_{uuid.uuid4().hex[:8]}.{ext}"
    full_path = os.path.join(app.config["UPLOAD_FOLDER"], new_name)
    file_storage.save(full_path)
    return new_name


def parse_decimal(value: str) -> Decimal:
    try:
        return Decimal(value)
    except (InvalidOperation, ValueError) as e:
        raise ValueError("Invalid numeric value.") from e


def parse_date(value: str) -> datetime.date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError) as e:
        raise ValueError("Invalid date.") from e


def make_full_name(first: str, middle: str | None, last: str) -> str:
    middle = (middle or "").strip()
    if middle:
        return f"{first} {middle} {last}".strip()
    return f"{first} {last}".strip()


CLASSES = list(range(1, 11))


@app.get("/")
def home():
    return render_template("index.html")


@app.route("/application", methods=["GET", "POST"])
def application_form():
    if request.method == "GET":
        return render_template("application.html", classes=CLASSES)

    try:
        # Personal details
        first_name = request.form.get("first_name", "").strip()
        middle_name = request.form.get("middle_name", "").strip() or None
        last_name = request.form.get("last_name", "").strip()
        gender = request.form.get("gender", "").strip()
        dob = parse_date(request.form.get("dob", ""))
        father_name = request.form.get("father_name", "").strip()
        mother_name = request.form.get("mother_name", "").strip()
        caste = request.form.get("caste", "").strip()
        mother_tongue = request.form.get("mother_tongue", "").strip()
        religion = request.form.get("religion", "").strip()

        # Academic details
        previous_school_name = request.form.get("previous_school_name", "").strip()
        previous_class = int(request.form.get("previous_class", "0"))
        previous_class_marks = parse_decimal(request.form.get("previous_class_marks", "0"))
        present_class = int(request.form.get("present_class", "0"))
        present_class_marks = parse_decimal(request.form.get("present_class_marks", "0"))

        # Contact
        address = request.form.get("address", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        alternative_phone = request.form.get("alternative_phone", "").strip() or None

        # Fee
        total_amount = parse_decimal(request.form.get("total_amount", "0"))

        if present_class not in CLASSES:
            raise ValueError("Present class is required.")

        # Documents
        aadhar_file = request.files.get("aadhar_file")
        tc_file = request.files.get("tc_file")
        caste_certificate_file = request.files.get("caste_certificate_file")
        photo_file = request.files.get("photo_file")

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                conn.start_transaction()

                # Generate per-class sequence + 3-digit code:
                # first digit = class, next two digits = count (seq)
                cursor.execute(
                    "SELECT COALESCE(MAX(student_seq), 0) FROM students WHERE class_level = %s FOR UPDATE",
                    (present_class,),
                )
                max_seq = cursor.fetchone()[0]
                student_seq = int(max_seq) + 1
                if student_seq > 99:
                    raise ValueError("Student limit for this class reached (max 99).")

                student_code = f"{present_class}{student_seq:02d}"

                cursor.execute(
                    """
                    INSERT INTO students (
                      class_level, student_seq, student_code,
                      first_name, middle_name, last_name, gender, dob,
                      father_name, mother_name, caste, mother_tongue, religion,
                      previous_school_name, previous_class, previous_class_marks,
                      present_class, present_class_marks,
                      address, email, phone, alternative_phone,
                      total_amount,
                      aadhar_filename, tc_filename, caste_certificate_filename, photo_filename
                    ) VALUES (
                      %s, %s, %s,
                      %s, %s, %s, %s, %s,
                      %s, %s, %s, %s, %s,
                      %s, %s, %s,
                      %s, %s,
                      %s, %s, %s, %s,
                      %s,
                      %s, %s, %s, %s
                    )
                    """,
                    (
                        present_class,
                        student_seq,
                        student_code,
                        first_name,
                        middle_name,
                        last_name,
                        gender,
                        dob,
                        father_name,
                        mother_name,
                        caste,
                        mother_tongue,
                        religion,
                        previous_school_name,
                        previous_class,
                        previous_class_marks,
                        present_class,
                        present_class_marks,
                        address,
                        email,
                        phone,
                        alternative_phone,
                        total_amount,
                        None,
                        None,
                        None,
                        None,
                    ),
                )

                student_id = cursor.lastrowid

                # Save docs and update row
                aadhar_filename = None
                tc_filename = None
                caste_certificate_filename = None
                photo_filename = None

                if aadhar_file and aadhar_file.filename:
                    aadhar_filename = save_upload(aadhar_file, student_code=student_code, doc_type="aadhar")
                if tc_file and tc_file.filename:
                    tc_filename = save_upload(tc_file, student_code=student_code, doc_type="tc")
                if caste_certificate_file and caste_certificate_file.filename:
                    caste_certificate_filename = save_upload(
                        caste_certificate_file,
                        student_code=student_code,
                        doc_type="caste",
                    )
                if photo_file and photo_file.filename:
                    photo_filename = save_upload(photo_file, student_code=student_code, doc_type="photo")

                cursor.execute(
                    """
                    UPDATE students
                    SET aadhar_filename=%s, tc_filename=%s, caste_certificate_filename=%s, photo_filename=%s
                    WHERE id=%s
                    """,
                    (
                        aadhar_filename,
                        tc_filename,
                        caste_certificate_filename,
                        photo_filename,
                        student_id,
                    ),
                )

                conn.commit()
        finally:
            conn.close()

        flash(f"Student added successfully. Student ID: {student_code}", "success")
        return redirect(url_for("student_management"))

    except Exception as e:
        flash(str(e), "error")
        return render_template("application.html", classes=CLASSES), 400


@app.route("/students", methods=["GET"])
def student_management():
    class_level = request.args.get("class_level", "").strip()

    total_strength_row = None
    class_students = []
    counts_by_class = {}

    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM students")
            total_strength_row = cursor.fetchone()[0]

            for c in CLASSES:
                cursor.execute("SELECT COUNT(*) FROM students WHERE class_level=%s", (c,))
                counts_by_class[c] = cursor.fetchone()[0]

            if class_level and class_level.isdigit():
                cl = int(class_level)
                if cl in CLASSES:
                    cursor.execute(
                        """
                        SELECT
                          id, student_code, first_name, middle_name, last_name, present_class
                        FROM students
                        WHERE class_level=%s
                        ORDER BY student_seq ASC
                        """,
                        (cl,),
                    )
                    class_students = cursor.fetchall()
    finally:
        conn.close()

    return render_template(
        "students.html",
        classes=CLASSES,
        total_strength=total_strength_row,
        selected_class=(int(class_level) if class_level.isdigit() and int(class_level) in CLASSES else None),
        counts_by_class=counts_by_class,
        class_students=class_students,
    )


@app.route("/students/edit/<int:student_id>", methods=["GET", "POST"])
def edit_student(student_id: int):
    conn = get_connection()
    try:
        if request.method == "GET":
            with conn.cursor(dictionary=True) as cursor:
                cursor.execute("SELECT * FROM students WHERE id=%s", (student_id,))
                row = cursor.fetchone()
            if not row:
                flash("Student not found.", "error")
                return redirect(url_for("student_management"))

            return render_template("edit_student.html", student=row, classes=CLASSES)

        # POST update
        form = request.form
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM students WHERE id=%s", (student_id,))
            existing = cursor.fetchone()
            if not existing:
                flash("Student not found.", "error")
                return redirect(url_for("student_management"))

        # Read inputs (keep class_level/student_seq/student_code unchanged)
        first_name = form.get("first_name", "").strip()
        middle_name = form.get("middle_name", "").strip() or None
        last_name = form.get("last_name", "").strip()
        gender = form.get("gender", "").strip()
        dob = parse_date(form.get("dob", ""))
        father_name = form.get("father_name", "").strip()
        mother_name = form.get("mother_name", "").strip()
        caste = form.get("caste", "").strip()
        mother_tongue = form.get("mother_tongue", "").strip()
        religion = form.get("religion", "").strip()

        previous_school_name = form.get("previous_school_name", "").strip()
        previous_class = int(form.get("previous_class", "0"))
        previous_class_marks = parse_decimal(form.get("previous_class_marks", "0"))
        present_class_marks = parse_decimal(form.get("present_class_marks", "0"))

        address = form.get("address", "").strip()
        email = form.get("email", "").strip()
        phone = form.get("phone", "").strip()
        alternative_phone = form.get("alternative_phone", "").strip() or None

        total_amount = parse_decimal(form.get("total_amount", "0"))

        # Documents (optional on edit)
        aadhar_file = request.files.get("aadhar_file")
        tc_file = request.files.get("tc_file")
        caste_certificate_file = request.files.get("caste_certificate_file")
        photo_file = request.files.get("photo_file")

        # Need student_code for naming uploads
        with conn.cursor() as cursor:
            cursor.execute("SELECT student_code FROM students WHERE id=%s", (student_id,))
            student_code = cursor.fetchone()[0]

        conn.start_transaction()
        try:
            with conn.cursor() as cursor:
                # Update main fields
                cursor.execute(
                    """
                    UPDATE students
                    SET
                      first_name=%s,
                      middle_name=%s,
                      last_name=%s,
                      gender=%s,
                      dob=%s,
                      father_name=%s,
                      mother_name=%s,
                      caste=%s,
                      mother_tongue=%s,
                      religion=%s,
                      previous_school_name=%s,
                      previous_class=%s,
                      previous_class_marks=%s,
                      present_class_marks=%s,
                      address=%s,
                      email=%s,
                      phone=%s,
                      alternative_phone=%s,
                      total_amount=%s
                    WHERE id=%s
                    """,
                    (
                        first_name,
                        middle_name,
                        last_name,
                        gender,
                        dob,
                        father_name,
                        mother_name,
                        caste,
                        mother_tongue,
                        religion,
                        previous_school_name,
                        previous_class,
                        previous_class_marks,
                        present_class_marks,
                        address,
                        email,
                        phone,
                        alternative_phone,
                        total_amount,
                        student_id,
                    ),
                )

                # Save docs if new files provided; otherwise keep old filenames
                cursor.execute(
                    """
                    SELECT aadhar_filename, tc_filename, caste_certificate_filename, photo_filename
                    FROM students
                    WHERE id=%s
                    """,
                    (student_id,),
                )
                old_docs = cursor.fetchone()
                aadhar_filename_old, tc_filename_old, caste_filename_old, photo_filename_old = old_docs

                aadhar_filename_new = aadhar_filename_old
                tc_filename_new = tc_filename_old
                caste_filename_new = caste_filename_old
                photo_filename_new = photo_filename_old

                if aadhar_file and aadhar_file.filename:
                    aadhar_filename_new = save_upload(aadhar_file, student_code=student_code, doc_type="aadhar")
                if tc_file and tc_file.filename:
                    tc_filename_new = save_upload(tc_file, student_code=student_code, doc_type="tc")
                if caste_certificate_file and caste_certificate_file.filename:
                    caste_filename_new = save_upload(
                        caste_certificate_file,
                        student_code=student_code,
                        doc_type="caste",
                    )
                if photo_file and photo_file.filename:
                    photo_filename_new = save_upload(photo_file, student_code=student_code, doc_type="photo")

                cursor.execute(
                    """
                    UPDATE students
                    SET aadhar_filename=%s, tc_filename=%s, caste_certificate_filename=%s, photo_filename=%s
                    WHERE id=%s
                    """,
                    (
                        aadhar_filename_new,
                        tc_filename_new,
                        caste_filename_new,
                        photo_filename_new,
                        student_id,
                    ),
                )

                conn.commit()

        except Exception:
            conn.rollback()
            raise

        flash("Student details updated.", "success")
        with conn.cursor() as cursor:
            cursor.execute("SELECT class_level FROM students WHERE id=%s", (student_id,))
            cl = cursor.fetchone()[0]
        return redirect(url_for("student_management", class_level=cl))

    except Exception as e:
        flash(str(e), "error")
        return redirect(url_for("student_management"))
    finally:
        conn.close()


@app.route("/students/delete/<int:student_id>", methods=["POST"])
def delete_student(student_id: int):
    conn = get_connection()
    try:
        with conn.cursor(dictionary=True) as cursor:
            cursor.execute(
                "SELECT id, student_code, aadhar_filename, tc_filename, caste_certificate_filename, photo_filename FROM students WHERE id=%s",
                (student_id,),
            )
            row = cursor.fetchone()
            if not row:
                flash("Student not found.", "error")
                return redirect(url_for("student_management"))

        conn.start_transaction()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM students WHERE id=%s", (student_id,))
                conn.commit()
        except Exception:
            conn.rollback()
            raise

        # Remove files from disk (best-effort)
        for key in ["aadhar_filename", "tc_filename", "caste_certificate_filename", "photo_filename"]:
            filename = row.get(key)
            if filename:
                try:
                    os.remove(os.path.join(app.config["UPLOAD_FOLDER"], filename))
                except OSError:
                    pass

        flash("Student deleted successfully.", "success")
        return redirect(url_for("student_management"))
    except Exception as e:
        flash(str(e), "error")
        return redirect(url_for("student_management"))
    finally:
        conn.close()


@app.get("/attendance")
def attendance_page():
    return render_template("placeholder.html", title="Student Attendance", icon="fa-calendar-check")


@app.get("/marks")
def marks_page():
    return render_template("placeholder.html", title="Student Marks", icon="fa-graduation-cap")


if __name__ == "__main__":
    # For local development only. Use a production WSGI server for deployment.
    app.run(debug=True, host="0.0.0.0", port=5000)

