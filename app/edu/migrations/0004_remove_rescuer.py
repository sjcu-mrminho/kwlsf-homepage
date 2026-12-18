"""인명구조요원 과정을 없애요.

사용자가 2026-12-18에 알려 준 내용이에요: 인명구조요원 교육은 수상구조사로 통합되어 더는 없어요.
일정이 없는 과정은 지우고, 관리자 화면에서 일정을 이미 만들어 두었다면 지우지 않고 숨겨요.
"""
from django.db import migrations


def forward(apps, schema_editor):
    Course = apps.get_model("edu", "Course")
    Course.objects.filter(code="rescuer", sessions__isnull=True).delete()
    Course.objects.filter(code="rescuer").update(is_active=False)


def backward(apps, schema_editor):
    Course = apps.get_model("edu", "Course")
    if not Course.objects.filter(code="rescuer").update(is_active=True):
        Course.objects.create(
            code="rescuer", page="m1-3", name="인명구조요원", summary="40시간",
            hours=40, fee_note="신규 일반 300,000원, 학생단체 200,000원", order=3,
        )


class Migration(migrations.Migration):
    dependencies = [("edu", "0003_lifeguard1_and_lifeguard2_hours")]
    operations = [migrations.RunPython(forward, backward)]
