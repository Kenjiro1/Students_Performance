import csv

from backend.data_service import DataService


def make_service(tmp_path):
    path = tmp_path / "students.csv"
    rows = [
        {
                "Student_ID": "S1",
                "Study_Hours_Per_Day": "4.0",
                "Attendance_Percentage": "80.0",
                "AI_Tools_Usage_Hours": "1.0",
                "AI_Usage_Purpose": "Summary",
                "Sleep_Hours_Per_Night": "7.0",
                "Previous_GPA": "3.2",
                "Final_Exam_Score": "70.0",
            },
        {
                "Student_ID": "S2",
                "Study_Hours_Per_Day": "6.0",
                "Attendance_Percentage": "90.0",
                "AI_Tools_Usage_Hours": "",
                "AI_Usage_Purpose": "Concepts",
                "Sleep_Hours_Per_Night": "8.0",
                "Previous_GPA": "3.5",
                "Final_Exam_Score": "90.0",
            },
    ]
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    return DataService(path)


def test_summary_respects_score_and_purpose_filters(tmp_path):
    service = make_service(tmp_path)
    assert service.summary(score_min=80) == {
        "students": 1,
        "study_hours": 6.0,
        "attendance": 90.0,
        "previous_gpa": 3.5,
        "final_score": 90.0,
    }
    assert service.summary(purpose="Summary")["students"] == 1


def test_scatter_drops_missing_pairs_and_rejects_unknown_columns(tmp_path):
    service = make_service(tmp_path)
    result = service.scatter("Study_Hours_Per_Day", "Final_Exam_Score")
    assert result["ids"] == ["S1", "S2"]

    try:
        service.scatter("Student_ID", "Final_Exam_Score")
    except ValueError as error:
        assert "numeric" in str(error)
    else:
        raise AssertionError("Expected invalid chart column to be rejected")


def test_table_is_limited_and_returns_clean_missing_values(tmp_path):
    service = make_service(tmp_path)
    assert len(service.table(limit=1)) == 1
    assert service.table(limit=2)[1]["AI_Tools_Usage_Hours"] is None


def test_score_correlations_include_sample_size_and_handle_missing_values(tmp_path):
    service = make_service(tmp_path)
    correlations = service.correlations_with_score()
    assert correlations["Study_Hours_Per_Day"] == {"value": 1.0, "students": 2}
    assert correlations["AI_Tools_Usage_Hours"]["students"] == 1


def test_search_returns_exact_student_and_handles_missing_id(tmp_path):
    service = make_service(tmp_path)
    assert service.search("S1")["Student_ID"] == "S1"
    assert service.search("s1")["Student_ID"] == "S1"
    assert service.search("S999") is None


def test_student_ids_are_sorted_and_max_value_respects_filters(tmp_path):
    service = make_service(tmp_path)

    assert service.get_student_ids() == ["S1", "S2"]
    assert service.get_students_max_column_value("Final_Exam_Score") == 90.0
    assert service.get_students_max_column_value(
        "Final_Exam_Score", purpose="Summary"
    ) == 70.0
    assert service.get_students_max_column_value("AI_Tools_Usage_Hours") == 1.0


def test_student_ids_are_unique_and_sorted(tmp_path):
    path = tmp_path / "ids.csv"
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["Student_ID"])
        writer.writeheader()
        writer.writerows([
            {"Student_ID": "S2"},
            {"Student_ID": "S1"},
            {"Student_ID": "S2"},
        ])

    assert DataService(path).get_student_ids() == ["S1", "S2"]


def test_max_value_rejects_non_numeric_columns(tmp_path):
    service = make_service(tmp_path)

    try:
        service.get_students_max_column_value("AI_Usage_Purpose")
    except ValueError as error:
        assert "numeric" in str(error)
    else:
        raise AssertionError("Expected non-numeric columns to be rejected")


def test_average_statistics_respects_filters_and_rejects_non_numeric_columns(tmp_path):
    service = make_service(tmp_path)

    assert service.get_average_statistics("Final_Exam_Score") == 80.0
    assert service.get_average_statistics(
        "Final_Exam_Score", purpose="Summary"
    ) == 70.0
    assert service.get_average_statistics("AI_Tools_Usage_Hours") == 1.0
    assert service.get_average_statistics(
        "Final_Exam_Score", score_min=100
    ) is None

    try:
        service.get_average_statistics("AI_Usage_Purpose")
    except ValueError as error:
        assert "numeric" in str(error)
    else:
        raise AssertionError("Expected non-numeric columns to be rejected")
