from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List

DATE_FMT = "%Y-%m-%d"
DATA_FILE = Path("trainees.json")
ROLE_DURATIONS = {
    "Bác sĩ Y khoa": 12,
    "Điều dưỡng": 6,
    "Y sĩ đa khoa": 9,
}


@dataclass
class Trainee:
    full_name: str
    title: str
    department_start_date: str
    department_end_date: str
    instructor: str
    department: str
    end_date_notice_days: int = 7

    def start(self) -> date:
        return datetime.strptime(self.department_start_date, DATE_FMT).date()

    def end(self) -> date:
        return datetime.strptime(self.department_end_date, DATE_FMT).date()


class TraineeManager:
    def __init__(self, data_file: Path = DATA_FILE):
        self.data_file = data_file
        self.trainees: List[Trainee] = []
        self.load()

    def load(self) -> None:
        if not self.data_file.exists():
            self.trainees = []
            return
        raw = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.trainees = [Trainee(**item) for item in raw]

    def save(self) -> None:
        raw = [asdict(item) for item in self.trainees]
        self.data_file.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def overlap(a_start: date, a_end: date, b_start: date, b_end: date) -> bool:
        return max(a_start, b_start) <= min(a_end, b_end)

    def instructor_load(self, instructor: str, start: date, end: date) -> int:
        count = 0
        for t in self.trainees:
            if t.instructor != instructor:
                continue
            if self.overlap(start, end, t.start(), t.end()):
                count += 1
        return count

    def add_trainee(self, trainee: Trainee) -> None:
        concurrent = self.instructor_load(trainee.instructor, trainee.start(), trainee.end())
        if concurrent >= 5:
            raise ValueError(
                f"Người hướng dẫn '{trainee.instructor}' đã đủ 5 học viên trong cùng thời điểm."
            )
        self.trainees.append(trainee)
        self.save()

    def nearing_end(self, within_days: int = 7) -> List[Trainee]:
        today = date.today()
        horizon = today + timedelta(days=within_days)
        return [t for t in self.trainees if today <= t.end() <= horizon]

    def overdue_or_complete_by_role(self) -> List[dict]:
        today = date.today()
        result = []
        for t in self.trainees:
            standard_months = ROLE_DURATIONS.get(t.title)
            if not standard_months:
                continue
            expected_end = t.start() + timedelta(days=standard_months * 30)
            if today >= expected_end:
                result.append(
                    {
                        "full_name": t.full_name,
                        "title": t.title,
                        "instructor": t.instructor,
                        "expected_end": expected_end.strftime(DATE_FMT),
                    }
                )
        return result


def prompt_date(label: str) -> str:
    while True:
        text = input(f"{label} ({DATE_FMT}): ").strip()
        try:
            datetime.strptime(text, DATE_FMT)
            return text
        except ValueError:
            print("Sai định dạng ngày, vui lòng nhập YYYY-MM-DD.")


def add_flow(manager: TraineeManager) -> None:
    print("\n== Nhập học viên thực hành ==")
    full_name = input("Họ tên học viên: ").strip()
    title = input("Chức danh (Bác sĩ Y khoa/Điều dưỡng/Y sĩ đa khoa): ").strip()
    department = input("Khoa thực hành: ").strip()
    start = prompt_date("Ngày bắt đầu thực hành tại khoa")
    end = prompt_date("Ngày kết thúc tại khoa")
    instructor = input("Người hướng dẫn tại khoa: ").strip()
    notice_days = input("Thông báo trước ngày kết thúc khoa (số ngày, mặc định 7): ").strip()
    notice_days_int = int(notice_days) if notice_days else 7

    trainee = Trainee(
        full_name=full_name,
        title=title,
        department=department,
        department_start_date=start,
        department_end_date=end,
        instructor=instructor,
        end_date_notice_days=notice_days_int,
    )
    manager.add_trainee(trainee)
    print("Đã thêm học viên thành công.")


def list_flow(manager: TraineeManager) -> None:
    if not manager.trainees:
        print("Chưa có dữ liệu học viên.")
        return
    print("\n== Danh sách học viên ==")
    for idx, t in enumerate(manager.trainees, start=1):
        print(
            f"{idx}. {t.full_name} | {t.title} | {t.department} | {t.department_start_date} -> {t.department_end_date} | HD: {t.instructor}"
        )


def summary_flow(manager: TraineeManager) -> None:
    print("\n== Tổng hợp tới hạn kết thúc khoa (7 ngày tới) ==")
    nearing = manager.nearing_end(7)
    if not nearing:
        print("Không có học viên sắp tới hạn trong 7 ngày.")
    else:
        for t in nearing:
            print(f"- {t.full_name} ({t.title}) kết thúc khoa ngày {t.department_end_date}")

    print("\n== Tổng hợp hoàn thành theo chuẩn thời gian chức danh ==")
    print("Chuẩn thời gian: Bác sĩ Y khoa 12 tháng | Điều dưỡng 6 tháng | Y sĩ đa khoa 9 tháng")
    completed = manager.overdue_or_complete_by_role()
    if not completed:
        print("Chưa có học viên nào tới hạn theo chuẩn chức danh.")
    else:
        for item in completed:
            print(
                f"- {item['full_name']} ({item['title']}) | Người hướng dẫn: {item['instructor']} | Dự kiến hoàn thành: {item['expected_end']}"
            )


def main() -> None:
    manager = TraineeManager()
    menu = """
===== PHẦN MỀM QUẢN LÝ HỌC VIÊN THỰC HÀNH =====
1. Thêm học viên
2. Xem danh sách học viên
3. Tổng hợp học viên tới hạn
4. Thoát
"""

    while True:
        print(menu)
        choice = input("Chọn chức năng: ").strip()
        try:
            if choice == "1":
                add_flow(manager)
            elif choice == "2":
                list_flow(manager)
            elif choice == "3":
                summary_flow(manager)
            elif choice == "4":
                print("Tạm biệt.")
                break
            else:
                print("Lựa chọn không hợp lệ.")
        except ValueError as err:
            print(f"Lỗi: {err}")


if __name__ == "__main__":
    main()
