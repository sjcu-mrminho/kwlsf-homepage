"""수상구조사 1급 사전교육을 더하고, 2급 사전교육을 40시간으로 고쳐요.

사용자가 2026-12-18에 알려 준 내용이에요: 1급은 64시간(이론 16, 실습 48), 2급은 40시간.
이미 관리자 화면에서 2급 설명을 고쳤다면 그 내용은 건드리지 않아요.
"""
from django.db import migrations


def forward(apps, schema_editor):
    Course = apps.get_model("edu", "Course")
    Course.objects.get_or_create(
        code="lifeguard1",
        defaults={"page": "m1-6", "name": "수상구조사 1급 사전교육", "summary": "64시간, 국비·일반, 주말반", "hours": 64, "fee_note": "", "order": 0},
    )
    Course.objects.filter(code="lifeguard2", hours=64).update(hours=40)
    Course.objects.filter(code="lifeguard2", summary="64시간, 국비·일반, 주말반").update(summary="40시간, 국비·일반, 주말반")


def backward(apps, schema_editor):
    Course = apps.get_model("edu", "Course")
    Course.objects.filter(code="lifeguard1", sessions__isnull=True).delete()
    Course.objects.filter(code="lifeguard2", hours=40).update(hours=64)
    Course.objects.filter(code="lifeguard2", summary="40시간, 국비·일반, 주말반").update(summary="64시간, 국비·일반, 주말반")


class Migration(migrations.Migration):
    dependencies = [("edu", "0002_initial_courses")]
    operations = [migrations.RunPython(forward, backward)]
