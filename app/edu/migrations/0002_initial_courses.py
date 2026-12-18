"""시안에 있는 교육과정 다섯 개를 처음에 넣어요.

내용은 지금 홈페이지에 있던 것만 썼어요. 교육비가 비어 있는 과정은 화면에 '확인 필요'로 나와요.
관리자 화면 > 교육과정에서 고칠 수 있어요.
"""
from django.db import migrations

COURSES = [
    # code, page, name, summary, hours, fee_note
    ("lifeguard2", "m1-1", "수상구조사 2급 사전교육", "64시간, 국비·일반, 주말반", 64, ""),
    ("lifeguard-renewal", "m1-2", "수상구조사 보수교육", "2년마다, 종합구조 능력 평가 포함", None, ""),
    ("rescuer", "m1-3", "인명구조요원", "40시간", 40, "신규 일반 300,000원, 학생단체 200,000원"),
    ("rafting", "m1-4", "래프팅가이드", "40시간", 40, "신규 일반 250,000원, 학생단체 150,000원"),
    ("firstaid", "m1-5", "응급처치요원", "9과목", None, ""),
]


def add(apps, schema_editor):
    Course = apps.get_model("edu", "Course")
    for order, (code, page, name, summary, hours, fee) in enumerate(COURSES, start=1):
        Course.objects.get_or_create(code=code, defaults={"page": page, "name": name, "summary": summary, "hours": hours, "fee_note": fee, "order": order})


def remove(apps, schema_editor):
    apps.get_model("edu", "Course").objects.filter(code__in=[c[0] for c in COURSES], sessions__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("edu", "0001_initial")]
    operations = [migrations.RunPython(add, remove)]
