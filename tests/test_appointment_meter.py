import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from appointment_meter import Appointment, meter_appointment


def test_appointment_is_one_customer_unit_and_safe_notice():
    usage, notice = meter_appointment(Appointment("clinic-17", "appt-204"))

    assert usage == type(usage)("clinic-17", 1, "appt-204")
    assert notice.message == "Appointment appt-204 is ready for clinic-17"
