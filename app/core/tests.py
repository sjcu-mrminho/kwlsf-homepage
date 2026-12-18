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
        for url in ["/admin/edu/application/?todo=new", "/admin/edu/application/?todo=unpaid", "/admin/edu/application/?todo=complete",
                    "/admin/edu/session/?phase=now", "/admin/community/post/?board__exact=qna&answered=no",
                    "/admin/accounts/profile/?renewal=soon", "/admin/auth/user/?role=instructor"]:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertNotIn("?e=1", r.get("Location", ""), url)
        self.assertContains(self.client.get("/admin/"), "오늘 챙길 일")

    def test_role_actions(self):
        from accounts.models import Profile
        boss = User.objects.create_superuser("boss", "b@example.com", "x" * 12)
        u = User.objects.create_user("t1", password="x" * 12)
        Profile.objects.create(user=u, name="강사", phone="010")
        self.client.force_login(boss)
        self.client.post("/admin/auth/user/", {"action": "to_instructor", "_selected_action": [u.pk]})
        u.refresh_from_db()
        self.assertEqual((u.profile.role, u.is_staff), ("instructor", False))
        self.client.post("/admin/auth/user/", {"action": "to_manager", "_selected_action": [u.pk]})
        u.refresh_from_db()
        self.assertTrue(u.is_staff)
        self.assertTrue(u.groups.filter(name="관리자").exists())
        self.client.force_login(u)  # 관리자 그룹으로 관리자 화면이 열려요
        self.assertEqual(self.client.get("/admin/edu/application/").status_code, 200)


class RoleTest(TestCase):
    def setUp(self):
        from accounts.models import Profile
        from accounts.roles import INSTRUCTOR, set_role
        self.s = Session.objects.create(course=Course.objects.get(code="lifeguard2"), title="강사 반",
                                        starts_on=timezone.localdate() - timedelta(days=1))
        self.other = Session.objects.create(course=self.s.course, title="다른 반", starts_on=timezone.localdate())
        self.t = User.objects.create_user("teacher", password="x" * 12)
        Profile.objects.create(user=self.t, name="김강사", phone="010")
        set_role(self.t, INSTRUCTOR)
        self.s.instructors.add(self.t)
        mk = dict(name="수강생", birth="1990-01-01", phone="010-2", funding="일반", agreed_privacy_at=timezone.now())
        self.a = Application.objects.create(session=self.s, status=Application.CONFIRMED, **mk)
        self.b = Application.objects.create(session=self.s, **mk | {"phone": "010-3"})
        self.c = Application.objects.create(session=self.other, status=Application.CONFIRMED, **mk | {"phone": "010-4"})
        self.student = User.objects.create_user("stu", password="x" * 12)

    def test_student_cannot_teach_or_answer(self):
        self.client.force_login(self.student)
        me = self.client.get("/api/me").json()["user"]
        self.assertEqual(me["role"], "student")
        self.assertNotIn("teach", me["can"])
        self.assertEqual(self.client.get("/api/teaching").status_code, 403)
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_instructor_sees_only_own_class_and_completes(self):
        self.client.force_login(self.t)
        self.assertEqual(self.client.get("/admin/").status_code, 302)  # 강사는 관리자 화면에 못 들어가요
        rows = self.client.get("/api/teaching").json()["sessions"]
        self.assertEqual([r["id"] for r in rows], [self.s.id])
        self.assertEqual(self.client.get(f"/api/teaching/{self.other.id}").status_code, 404)
        self.assertEqual(self.client.post(f"/api/teaching/students/{self.c.number}/complete").status_code, 404)
        self.assertEqual(self.client.post(f"/api/teaching/students/{self.b.number}/complete").status_code, 400)  # 확정 전
        self.assertEqual(self.client.post(f"/api/teaching/students/{self.a.number}/complete").status_code, 200)
        self.a.refresh_from_db()
        self.assertEqual(self.a.status, Application.COMPLETED)
        self.assertEqual(self.client.get(f"/api/certificates/{self.a.number}").status_code, 200)
        summary = self.client.get("/api/me/summary").json()["summary"]
        self.assertEqual(summary["teaching"], 1)

    def test_instructor_answers_qna(self):
        p = Post.objects.create(board=Post.QNA, title="q", body="b", author_name="x")
        self.client.force_login(self.t)
        r = self.client.post(f"/api/posts/{p.id}/answers", json.dumps({"body": "답"}), content_type="application/json")
        self.assertEqual(r.status_code, 201)


class VisibilityTest(TestCase):
    def test_hidden_reasons_and_admin_column(self):
        c = Course.objects.get(code="lifeguard2")
        s = Session.objects.create(course=c, title="숨긴 반", is_published=False,
                                   ends_on=timezone.localdate() - timedelta(days=1))
        self.assertEqual(len(s.hidden_reasons()), 2)
        self.assertNotIn(s.id, [x["id"] for x in self.client.get("/api/sessions").json()["sessions"]])
        s.is_published, s.ends_on = True, None
        s.save()
        self.assertEqual(s.hidden_reasons(), [])
        self.assertIn(s.id, [x["id"] for x in self.client.get("/api/sessions").json()["sessions"]])
        boss = User.objects.create_superuser("boss", "b@example.com", "x" * 12)
        self.client.force_login(boss)
        self.assertContains(self.client.get("/admin/edu/session/"), "보여요")
        self.assertEqual(self.client.get(f"/admin/edu/session/{s.id}/change/").status_code, 200)


class SaveCheckTest(TestCase):
    def post(self, **over):
        c = Course.objects.get(code="lifeguard1")
        d = {"course": c.id, "title": "주말반", "is_published": "on",
             "starts_on": "2026-12-01", "ends_on": "2026-12-06", "schedule_note": "",
             "apply_start_0": "", "apply_start_1": "", "apply_end_0": "", "apply_end_1": "",
             "capacity": "20", "fee": "", "allow_national": "on", "allow_general": "on",
             "applications-TOTAL_FORMS": "0", "applications-INITIAL_FORMS": "0",
             "applications-MIN_NUM_FORMS": "0", "applications-MAX_NUM_FORMS": "0",
             "days-TOTAL_FORMS": "0", "days-INITIAL_FORMS": "0",
             "days-MIN_NUM_FORMS": "0", "days-MAX_NUM_FORMS": "1000"}
        d.update(over)
        return self.client.post("/admin/edu/session/add/", {k: v for k, v in d.items() if v is not None})

    def test_asks_before_saving_hidden_or_closed(self):
        boss = User.objects.create_superuser("boss", "b@example.com", "x" * 12)
        self.client.force_login(boss)
        today = timezone.localdate()
        before = Session.objects.count()
        r = self.post(starts_on=str(today - timedelta(days=17)), ends_on=str(today - timedelta(days=12)))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "홈페이지 교육일정에 보이지 않아요")
        self.assertContains(r, 'type="checkbox" name="confirm_save"')
        r = self.post(starts_on=str(today - timedelta(days=17)), ends_on=str(today + timedelta(days=12)))
        self.assertContains(r, "&#x27;마감&#x27;으로 보이고")
        self.assertEqual(Session.objects.count(), before)
        r = self.post(starts_on=str(today + timedelta(days=5)), ends_on=str(today + timedelta(days=3)))
        self.assertContains(r, "교육 종료일이 시작일보다 빨라요")
        r = self.post(starts_on=str(today - timedelta(days=17)), ends_on=str(today - timedelta(days=12)),
                      confirm_save="on")
        self.assertEqual(r.status_code, 302)
        r = self.post(title="다음 달 반", starts_on=str(today + timedelta(days=20)),
                      ends_on=str(today + timedelta(days=26)))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Session.objects.count(), before + 2)


class SessionDayTest(SaveCheckTest):
    test_asks_before_saving_hidden_or_closed = None
    def test_fill_five_days_and_show_them(self):
        boss = User.objects.create_superuser("boss", "b@example.com", "x" * 12)
        self.client.force_login(boss)
        today = timezone.localdate()
        sat = today + timedelta(days=(5 - today.weekday()) % 7 + 14)
        l2 = str(Course.objects.get(code="lifeguard2").id)
        r = self.post(title="채우기 반", course=l2, starts_on=str(sat + timedelta(days=1)), ends_on="", fill_days="on")
        self.assertContains(r, "토요일일 때만")
        r = self.post(title="채우기 반", course=l2, starts_on=str(sat), ends_on="", fill_days="on")
        self.assertEqual(r.status_code, 302)
        s = Session.objects.get(title="채우기 반")
        days = list(s.days.all())
        self.assertEqual([d.date.weekday() for d in days], [5, 6, 4, 5, 6])
        self.assertEqual(s.ends_on, sat + timedelta(days=8))
        self.assertEqual([d.kind for d in days], ["theory", "practice", "practice", "practice", "theory"])
        self.assertEqual((days[-1].kind, days[-1].topic), ("theory", "심폐소생술"))
        api = self.client.get("/api/sessions?course=lifeguard2").json()["sessions"]
        got = next(x for x in api if x["id"] == s.id)["days"]
        self.assertEqual(got[-1]["kind_label"], "이론")
        self.assertEqual(got[0]["weekday"], "토")
        self.assertContains(self.client.get("/admin/edu/session/"), "이론 2일, 실습 3일")
        # 기간 밖 날짜는 막아요
        r = self.post(title="밖 반", starts_on=str(sat), ends_on=str(sat + timedelta(days=1)),
                      **{"days-TOTAL_FORMS": "1", "days-0-date": str(sat + timedelta(days=5)), "days-0-kind": "theory"})
        self.assertContains(r, "사이 날짜가 아니에요")

        # 1급은 다섯 날 채우기를 쓸 수 없고, 이전 반을 복사해요
        r = self.post(title="1급 반", starts_on=str(sat), ends_on="", fill_days="on")
        self.assertContains(r, "1급은 정해진 틀이 없어요")
        nxt = sat + timedelta(days=30)
        r = self.post(title="1급 반", starts_on=str(nxt), ends_on="", copy_from=str(s.id))
        self.assertEqual(r.status_code, 302)
        c = Session.objects.get(title="1급 반")
        self.assertEqual([d.date - nxt for d in c.days.all()], [d.date - sat for d in days])
        self.assertEqual(c.ends_on, nxt + timedelta(days=8))
        self.assertEqual([d.kind for d in c.days.all()], [d.kind for d in days])


class CommentTest(TestCase):
    def test_review_comments(self):
        from accounts.roles import INSTRUCTOR, set_role
        from community.models import Answer, Post
        a = User.objects.create_user("writer1", "w@example.com", "x" * 12)
        b = User.objects.create_user("reader1", "r@example.com", "x" * 12)
        from accounts.models import Profile
        for u, n in ((a, "김바다"), (b, "이파도")):
            Profile.objects.create(user=u, name=n, phone="010-0000-0000")
        p = Post.objects.create(board=Post.REVIEW, title="합격했어요", body="후기", author=a, author_name="김바다")
        q = Post.objects.create(board=Post.QNA, title="질문", body="?", author=a, author_name="김바다")
        r = self.client.post(f"/api/posts/{p.id}/comments", {"body": "축하해요"}, content_type="application/json")
        self.assertEqual(r.status_code, 401)
        self.client.force_login(b)
        d = self.client.get(f"/api/posts/{p.id}").json()["post"]
        self.assertTrue(d["can_comment"])
        r = self.client.post(f"/api/posts/{p.id}/comments", {"body": "축하해요"}, content_type="application/json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["comment"]["who"], "이*도")
        self.assertEqual(self.client.post(f"/api/posts/{q.id}/comments", {"body": "x"},
                                          content_type="application/json").status_code, 400)
        rows = self.client.get("/api/posts?board=review").json()["posts"]
        self.assertEqual(next(x for x in rows if x["id"] == p.id)["comments"], 1)
        # 관리자 화면에서 단 댓글도 홈페이지에 나와요
        boss = User.objects.create_superuser("boss", "b@example.com", "x" * 12)
        Answer.objects.create(post=p, author=boss, body="연합회 축하")
        got = self.client.get(f"/api/posts/{p.id}").json()["post"]["answers"]
        self.assertEqual([(x["who"], x["body"]) for x in got], [("이*도", "축하해요"), ("연합회", "연합회 축하")])
        self.assertEqual([x["can_delete"] for x in got], [True, False])
        self.assertEqual(self.client.post(f"/api/answers/{got[1]['id']}/delete").status_code, 403)
        self.assertEqual(self.client.post(f"/api/answers/{got[0]['id']}/delete").status_code, 200)
        self.assertEqual(Answer.objects.filter(post=p).count(), 1)


class FinalCheckTest(TestCase):
    """역할별 최종 점검에서 나온 문제가 다시 생기지 않게 확인해요."""

    def setUp(self):
        from accounts.models import Profile
        from accounts.roles import MANAGER, set_role
        self.boss = User.objects.create_superuser("boss", "b@example.com", "x" * 12)
        self.mgr = User.objects.create_user("mgr", password="x" * 12)
        Profile.objects.create(user=self.mgr, name="김관리", phone="010-1")
        set_role(self.mgr, MANAGER)
        self.l2 = Course.objects.get(code="lifeguard2")

    def test_manager_cannot_touch_superuser(self):
        self.client.force_login(self.mgr)
        r = self.client.post(f"/admin/auth/user/{self.boss.pk}/password/", {"password1": "Zz9!" * 4, "password2": "Zz9!" * 4})
        self.assertEqual(r.status_code, 403)
        self.boss.refresh_from_db()
        self.assertTrue(self.boss.check_password("x" * 12))
        self.assertEqual(self.client.get(f"/admin/auth/user/{self.boss.pk}/delete/").status_code, 403)
        self.assertEqual(self.client.get("/admin/auth/group/").status_code, 403)
        self.assertEqual(self.client.get("/admin/auth/user/").status_code, 200)  # 회원 목록은 그대로 써요

    def test_admin_can_add_application_by_hand(self):
        s = Session.objects.create(course=self.l2, title="손 신청 반", allow_general=True,
                                   starts_on=timezone.localdate() + timedelta(days=10))
        self.client.force_login(self.mgr)
        r = self.client.post("/admin/edu/application/add/", {
            "status": "applied", "payment_status": "unpaid", "session": s.pk, "funding": "일반",
            "name": "전화신청", "birth": "1990-01-01", "phone": "010-7777-0000", "email": ""})
        self.assertEqual(r.status_code, 302, r.content.decode()[:500])
        a = Application.objects.get(name="전화신청")
        self.assertIsNotNone(a.agreed_privacy_at)

    def test_completion_action_follows_rules(self):
        mk = dict(name="수강생", birth="1990-01-01", funding="일반", agreed_privacy_at=timezone.now())
        done = Session.objects.create(course=self.l2, title="끝난 반", starts_on=timezone.localdate() - timedelta(days=20),
                                      ends_on=timezone.localdate() - timedelta(days=10))
        later = Session.objects.create(course=self.l2, title="시작 전 반", starts_on=timezone.localdate() + timedelta(days=5))
        ok_ = Application.objects.create(session=done, status=Application.CONFIRMED, phone="010-1", **mk)
        new = Application.objects.create(session=done, phone="010-2", **mk)
        early = Application.objects.create(session=later, status=Application.CONFIRMED, phone="010-3", **mk)
        self.client.force_login(self.boss)
        self.client.post("/admin/edu/application/", {"action": "mark_completed", "_selected_action": [ok_.pk, new.pk, early.pk]})
        for x in (ok_, new, early):
            x.refresh_from_db()
        self.assertEqual(ok_.status, Application.COMPLETED)
        self.assertEqual(ok_.completed_on, done.ends_on)  # 끝난 반은 종료일로
        self.assertEqual((new.status, early.status), (Application.APPLIED, Application.CONFIRMED))

    def test_member_cannot_apply_twice_with_other_phone(self):
        s = Session.objects.create(course=self.l2, title="두 번 반", allow_general=True,
                                   starts_on=timezone.localdate() + timedelta(days=10))
        u = User.objects.create_user("stu", password="x" * 12)
        self.client.force_login(u)
        data = {"session": s.id, "name": "홍길동", "birth": "1990-01-01", "funding": "일반", "agree_privacy": True}
        r1 = self.client.post("/api/applications", json.dumps(data | {"phone": "010-1111-2222"}), content_type="application/json")
        r2 = self.client.post("/api/applications", json.dumps(data | {"phone": "010-1111-3333"}), content_type="application/json")
        self.assertEqual((r1.status_code, r2.status_code), (201, 400))
        self.assertIn("이미 신청한 반", r2.json()["error"])

    def test_missing_things_answer_in_json(self):
        r = self.client.get("/api/posts/999999")
        self.assertEqual(r.status_code, 404)
        self.assertIn("찾는 내용이 없어요", r.json()["error"])
        r = self.client.post("/api/posts/999999/comments")
        self.assertIn("로그인", r.json()["error"])  # 한글이 \u 글자로 바뀌지 않아요
        self.assertIn("로그인", r.content.decode())

    def test_teaching_detail_counts_students(self):
        from accounts.roles import INSTRUCTOR, set_role
        from accounts.models import Profile
        t = User.objects.create_user("t2", password="x" * 12)
        Profile.objects.create(user=t, name="이강사", phone="010-9")
        set_role(t, INSTRUCTOR)
        s = Session.objects.create(course=self.l2, title="강사 반", starts_on=timezone.localdate())
        s.instructors.add(t)
        Application.objects.create(session=s, name="가", birth="1990-01-01", phone="010-5", funding="일반",
                                   agreed_privacy_at=timezone.now())
        self.client.force_login(t)
        d = self.client.get(f"/api/teaching/{s.id}").json()
        self.assertEqual(d["session"]["students"], 1)
        self.assertEqual(self.client.get("/api/teaching/999999").json()["error"], "맡은 반이 아니거나 없는 반이에요.")

    def test_required_label_particle(self):
        from core.api import josa
        self.assertEqual(josa("신청번호", "을를"), "신청번호를")
        self.assertEqual(josa("이름", "을를"), "이름을")
        self.assertEqual(josa("강사", "으로"), "강사로")
        self.assertEqual(josa("관리자", "으로"), "관리자로")
        self.assertEqual(josa("강습생", "으로"), "강습생으로")


class CapacityRequiredTest(SaveCheckTest):
    test_asks_before_saving_hidden_or_closed = None

    def test_blank_capacity_refused(self):
        self.client.force_login(User.objects.create_superuser("boss", "b@example.com", "x" * 12))
        today = timezone.localdate()
        dates = dict(starts_on=str(today + timedelta(days=20)), ends_on=str(today + timedelta(days=26)))
        for bad in ("", "0"):
            r = self.post(capacity=bad, **dates)
            self.assertEqual(r.status_code, 200, bad)
        self.assertFalse(Session.objects.filter(title="주말반").exists())
        self.assertEqual(self.post(capacity="12", **dates).status_code, 302)
