"""Literal concept mentions; deliberately does not infer medical relationships."""
import re
import unicodedata

CONCEPTS = [
    ("diabetes", "Tiểu đường", "condition", ["diabetes", "tieu duong", "dai thao duong"]),
    ("type2", "Tiểu đường type 2", "condition", ["type 2 diabetes", "tieu duong type 2", "tieu duong tuyp 2", "dai thao duong typ 2"]),
    ("prediabetes", "Tiền tiểu đường", "condition", ["prediabetes", "tien tieu duong"]),
    ("a1c", "HbA1c", "test", ["a1c", "hba1c", "glycated hemoglobin"]),
    ("glucose", "Glucose", "measurement", ["glucose", "duong huyet", "blood sugar"]),
    ("insulin", "Insulin", "hormone", ["insulin"]),
    ("bmi", "BMI", "measurement", ["bmi", "body mass index", "chi so khoi co the"]),
    ("blood_pressure", "Huyết áp", "measurement", ["blood pressure", "huyet ap"]),
    ("activity", "Vận động thể chất", "lifestyle", ["physical activity", "exercise", "van dong", "tap the duc"]),
    ("nutrition", "Dinh dưỡng", "lifestyle", ["nutrition", "diet", "dinh duong", "che do an"]),
]


def extract_concepts(text):
    normalized = "".join(c for c in unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
                         if unicodedata.category(c) != "Mn")
    return [{"id": identifier, "name": name, "category": category}
            for identifier, name, category, aliases in CONCEPTS
            if any(re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", normalized) for alias in aliases)]
