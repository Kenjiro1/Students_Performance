import csv
import math
from pathlib import Path
from typing import Optional

NUMERIC_COLUMNS = {
    "Study_Hours_Per_Day",
    "Attendance_Percentage",
    "AI_Tools_Usage_Hours",
    "Sleep_Hours_Per_Night",
    "Previous_GPA",
    "Final_Exam_Score",
}


class DataService:
    def __init__(self, csv_path: Path) -> None:
        with csv_path.open(encoding="utf-8-sig", newline="") as dataset:
            reader = csv.DictReader(dataset)
            self.data = [
                {
                    key: self._number(value) if key in NUMERIC_COLUMNS else (value or None)
                    for key, value in row.items()
                }
                for row in reader
            ]

    @staticmethod
    def _number(value: Optional[str]) -> Optional[float]:
        if value is None or value.strip() == "":
            return None
        number = float(value)
        return number if math.isfinite(number) else None

    def filtered(
        self,
        purpose: Optional[str] = None,
        score_min: Optional[float] = None,
        score_max: Optional[float] = None,
    ) -> list[dict]:
        data = self.data
        if purpose:
            data = [row for row in data if (row["AI_Usage_Purpose"] or "Not reported") == purpose]
        if score_min is not None:
            data = [row for row in data if row["Final_Exam_Score"] is not None and row["Final_Exam_Score"] >= score_min]
        if score_max is not None:
            data = [row for row in data if row["Final_Exam_Score"] is not None and row["Final_Exam_Score"] <= score_max]
        return data

    def summary(
        self,
        purpose: Optional[str] = None,
        score_min: Optional[float] = None,
        score_max: Optional[float] = None,
    ) -> dict:
        data = self.filtered(purpose, score_min, score_max)
        return {
            "students": int(len(data)),
            "study_hours": self._mean(data, "Study_Hours_Per_Day"),
            "attendance": self._mean(data, "Attendance_Percentage"),
            "previous_gpa": self._mean(data, "Previous_GPA"),
            "final_score": self._mean(data, "Final_Exam_Score"),
        }

    @staticmethod
    def _mean(data: list[dict], column: str) -> Optional[float]:
        values = [row[column] for row in data if row[column] is not None]
        return round(sum(values) / len(values), 2) if values else None

    def metadata(self) -> dict:
        purposes = sorted({row["AI_Usage_Purpose"] or "Not reported" for row in self.data})
        return {"purposes": purposes, "numeric_columns": sorted(NUMERIC_COLUMNS)}

    def purpose_scores(
        self,
        purpose: Optional[str] = None,
        score_min: Optional[float] = None,
        score_max: Optional[float] = None,
    ) -> dict:
        data = self.filtered(purpose, score_min, score_max)
        values: dict[str, list[float]] = {}
        for row in data:
            score = row["Final_Exam_Score"]
            if score is not None:
                values.setdefault(row["AI_Usage_Purpose"] or "Not reported", []).append(score)
        grouped = sorted(
            ((label, round(sum(scores) / len(scores), 2)) for label, scores in values.items()),
            key=lambda item: item[1],
            reverse=True,
        )
        return {"labels": [item[0] for item in grouped], "values": [item[1] for item in grouped]}

    def purpose_counts(
        self,
        purpose: Optional[str] = None,
        score_min: Optional[float] = None,
        score_max: Optional[float] = None,
    ) -> dict:
        counts: dict[str, int] = {}
        for row in self.filtered(purpose, score_min, score_max):
            label = row["AI_Usage_Purpose"] or "Not reported"
            counts[label] = counts.get(label, 0) + 1
        ordered = sorted(counts.items(), key=lambda item: item[1], reverse=True)
        return {"labels": [item[0] for item in ordered], "values": [item[1] for item in ordered]}

    def correlations_with_score(
        self,
        purpose: Optional[str] = None,
        score_min: Optional[float] = None,
        score_max: Optional[float] = None,
    ) -> dict:
        data = self.filtered(purpose, score_min, score_max)
        target = "Final_Exam_Score"
        correlations = {}
        for column in sorted(NUMERIC_COLUMNS - {target}):
            pairs = [
                (row[column], row[target])
                for row in data
                if row[column] is not None and row[target] is not None
            ]
            if len(pairs) < 2:
                correlations[column] = {"value": None, "students": len(pairs)}
                continue
            x_mean = sum(pair[0] for pair in pairs) / len(pairs)
            y_mean = sum(pair[1] for pair in pairs) / len(pairs)
            numerator = sum((x - x_mean) * (y - y_mean) for x, y in pairs)
            x_variance = sum((x - x_mean) ** 2 for x, _ in pairs)
            y_variance = sum((y - y_mean) ** 2 for _, y in pairs)
            denominator = math.sqrt(x_variance * y_variance)
            correlations[column] = {
                "value": round(numerator / denominator, 3) if denominator else None,
                "students": len(pairs),
            }
        return correlations

    def scatter(
        self,
        x_column: str,
        y_column: str,
        purpose: Optional[str] = None,
        score_min: Optional[float] = None,
        score_max: Optional[float] = None,
    ) -> dict:
        if x_column not in NUMERIC_COLUMNS or y_column not in NUMERIC_COLUMNS:
            raise ValueError("Both chart columns must be numeric dataset columns.")
        data = [
            row for row in self.filtered(purpose, score_min, score_max)
            if row[x_column] is not None and row[y_column] is not None
        ]
        return {
            "x": [row[x_column] for row in data],
            "y": [row[y_column] for row in data],
            "ids": [row["Student_ID"] for row in data],
        }

    def histogram(
        self,
        column: str,
        purpose: Optional[str] = None,
        score_min: Optional[float] = None,
        score_max: Optional[float] = None,
    ) -> dict:
        if column not in NUMERIC_COLUMNS:
            raise ValueError("Chart column must be a numeric dataset column.")
        values = [
            row[column] for row in self.filtered(purpose, score_min, score_max)
            if row[column] is not None
        ]
        return {"values": values}

    def table(
        self,
        purpose: Optional[str] = None,
        score_min: Optional[float] = None,
        score_max: Optional[float] = None,
        limit: int = 12,
    ) -> list[dict]:
        return self.filtered(purpose, score_min, score_max)[:min(max(limit, 1), 100)]

    def search(self, student_id: str) -> Optional[dict]:
        normalized_id = student_id.strip().casefold()
        if not normalized_id:
            raise ValueError("Student ID is required.")
        for row in self.data:
            if str(row["Student_ID"]).strip().casefold() == normalized_id:
                return row
        return None

    def get_student_ids(self) -> list[str]:
        return sorted({row["Student_ID"] for row in self.data if row["Student_ID"] is not None})

    def get_students_max_column_value(
        self,
        column: str,
        purpose: Optional[str] = None,
        score_min: Optional[float] = None,
        score_max: Optional[float] = None,
    ) -> Optional[float]:
        if column not in NUMERIC_COLUMNS:
            raise ValueError("Column must be a numeric dataset column.")
        values = [
            row[column]
            for row in self.filtered(purpose, score_min, score_max)
            if row[column] is not None
        ]
        return max(values) if values else None

    def get_average_statistics(
        self,
        column: str,
        purpose: Optional[str] = None,
        score_min: Optional[float] = None,
        score_max: Optional[float] = None,
    ) -> Optional[float]:
        if column not in NUMERIC_COLUMNS:
            raise ValueError("Column must be a numeric dataset column.")
        values = [
            row[column]
            for row in self.filtered(purpose, score_min, score_max)
            if row[column] is not None
        ]
        return sum(values) / len(values) if values else None