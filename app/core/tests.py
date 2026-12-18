"""핵심 흐름 시험: docker compose exec app python manage.py test"""
import json
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from community.models import Notice, Post
from edu.models import Application, Course, Session


class ApiTest(TestCase):
    def setUp(self):
        self.course = Course.objects.get(code="lifeguard2")  # 처음 넣은 과정
        self.s = Session.objects.create(course=self.course, title="시험 반", capacity=1, allow_national=True,
                                        starts_on=timezone.localdate() + timedelta(days=20))

    def post(self, url, data):
        return self.client.post(url, json.dumps(data), content_type="application/json")

    def apply(self, phone="010-1111-2222", **extra):
        data = {"session": self.s.id, "name": "홍길동", "birth": "1990-01-01", "phone": phone, "funding": "일반", "agree_privacy": True}
        data.update(extra)
        return self.post("/api/applications", data)

    def test_healthz(self):
        self.assertEqual(self.client.get("/api/healthz", HTTP_HOST="10.0.1.23").status_code, 200)

    def test_courses_seeded(self):
        names = [c["name"] for c in self.client.get("/api/courses").json()["courses"]]
        self.assertEqual(len(names), 5)
        self.assertNotIn("인명구조요원", names)
        self.assertEqual(names[:2], ["수상구조사 1급 사전교육", "수상구조사 2급 사전교육"])

    def test_apply_capacity_duplicate_and_cancel(self):
        r = self.apply()
        self.assertEqual(r.status_code, 201, r.content)
        number = r.json()["application"]["number"]
        self.assertEqual(self.apply().status_code, 400)  # 같은 번호로 두 번
        self.assertIn("정원", self.apply(phone="010-3333-4444").json()["error"])  # 정원 1
        r = self.post("/api/applications/cancel", {"number": number, "name": "홍길동", "phone": "01011112222"})
        self.assertEqual(r.json()["application"]["status"], "cancelled")
        self.assertEqual(self.apply(phone="010-3333-4444").status_code, 201)  # 자리가 다시 남

    def test_apply_needs_consent_and_valid_funding(self):
        self.assertEqual(self.apply(agree_privacy=False).status_code, 400)
        self.assertEqual(self.apply(funding="없음").status_code, 400)

    def test_lookup_requires_all_three(self):
        number = self.apply().json()["application"]["number"]
        self.assertEqual(self.post("/api/applications/lookup", {"number": number, "name": "다른사람", "phone": "01011112222"}).status_code, 404)

    def test_signup_login_profile_certificate(self):
        r = self.post("/api/auth/signup", {"username": "member1", "password": "waterSafe#2026", "name": "이수영", "phone": "01022223333",
                                           "email": "m@example.com", "over14": True, "agree_terms": True, "agree_privacy": True})
        self.assertEqual(r.status_code, 201, r.content)
        number = self.apply(phone="010-2222-3333").json()["application"]["number"]
        a = Application.objects.get(number=number)
        self.assertIsNotNone(a.user)
        a.status, a.completed_on = Application.COMPLETED, timezone.localdate()
        a.save()
        self.assertEqual(len(self.client.get("/api/certificates").json()["certificates"]), 1)
        self.assertContains(self.client.get(f"/api/certificates/{number}"), "수 료 증")
        r = self.post("/api/me/update", {"cert_acquired_on": "2025-03-01"})
        self.assertEqual(r.json()["user"]["renewal_due"], "2027-03-01")
        self.client.logout()
        self.assertEqual(self.client.get("/api/applications/mine").status_code, 401)
        self.assertEqual(self.client.get(f"/api/certificates/{number}").status_code, 401)

    def test_boards(self):
        self.assertEqual(self.post("/api/posts", {"board": "review", "title": "t", "body": "b"}).status_code, 401)
        u = User.objects.create_user("w1", password="x" * 12)
        self.client.force_login(u)
        self.assertEqual(self.post("/api/posts", {"board": "files", "title": "t", "body": "b"}).status_code, 403)
        pid = self.post("/api/posts", {"board": "qna", "title": "질문", "body": "내용"}).json()["post"]["id"]
        self.assertEqual(self.post(f"/api/posts/{pid}/answers", {"body": "답"}).status_code, 403)  # 회원은 답변 못 함
        staff = User.objects.create_user("staff", password="x" * 12, is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.post(f"/api/posts/{pid}/answers", {"body": "답"}).status_code, 201)
        self.assertTrue(self.client.get("/api/posts?board=qna").json()["posts"][0]["answered"])
        Post.objects.filter(pk=pid).update(is_hidden=True)
        self.assertEqual(self.client.get("/api/posts?board=qna").json()["total"], 0)

    def test_notice_and_home(self):
        Notice.objects.create(title="공지", body="내용")
        self.assertEqual(len(self.client.get("/api/home").json()["notices"]), 1)


class AdminTest(TestCase):
    def test_admin_pages_open(self):
        admin = User.objects.create_superuser("boss", "b@example.com", "x" * 12)
        self.client.force_login(admin)
        for url in ["/admin/", "/admin/edu/session/", "/admin/edu/session/add/", "/admin/edu/application/", "/admin/edu/course/",
                    "/admin/edu/venue/", "/admin/community/post/", "/admin/community/post/add/", "/admin/community/notice/",
                    "/admin/auth/user/", "/admin/accounts/profile/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
