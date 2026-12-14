from unittest.mock import patch
import fitz
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from .models import StudentProfile, Resume
from ai_engine.models import AIAnalysis


class StudentFlow(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("learner")
        self.profile = StudentProfile.objects.create(
            user=self.user, gemini_api_key="synthetic-key"
        )
        self.client.force_login(self.user)

    def upload(self):
        with fitz.open() as doc:
            doc.new_page().insert_text((50, 50), "Python developer")
            pdf = SimpleUploadedFile("sample.pdf", doc.tobytes())
        self.client.post(
            "/resume/upload/", {"resume_file": pdf, "job_description": "Python"}
        )
        return Resume.objects.get()

    def test_registration(self):
        self.client.logout()
        for path in ["/", "/login/", "/register/"]:
            self.assertEqual(self.client.get(path).status_code, 200)
        for pw in ["123", "Lemon-0431-sprite!"]:
            self.client.post(
                "/register/",
                dict(
                    username="newstudent",
                    email="student@example.org",
                    password=pw,
                    confirm_password=pw,
                ),
            )
            self.assertEqual(
                User.objects.filter(username="newstudent").exists(), len(pw) > 3
            )
        self.client.post("/login/", dict(username="newstudent", password=pw))
        self.assertContains(self.client.get("/dashboard/"), "newstudent")
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertRedirects(self.client.post("/logout/"), "/login/")

    def test_pages_and_profile(self):
        for path in [
            "/dashboard/",
            "/profile/",
            "/resume/upload/",
            "/resume/history/",
            "/analysis/history/",
            "/ai-chat/",
        ]:
            self.assertNotContains(self.client.get(path), "synthetic-key")
        self.client.post(
            "/profile/",
            dict(college_name="Example", branch="B.Com", year=3, gemini_api_key=""),
        )
        self.profile.refresh_from_db()
        self.assertEqual(
            (self.profile.branch, self.profile.gemini_api_key),
            ("B.Com", "synthetic-key"),
        )
        self.client.post("/profile/", dict(remove_key="on"))
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.gemini_api_key)
        self.client.post("/profile/", dict(gemini_api_key="changed"))
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.gemini_api_key, "changed")

    def test_permissions(self):
        r = self.upload()
        self.client.force_login(User.objects.create_user("other", is_staff=True))
        for path in [
            f"/analysis/{r.pk}/",
            f"/resume/file/{r.pk}/",
            "/media/" + r.resume_file.name,
            "/students/admin/api-keys/",
        ]:
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.post(f"/resume/analyze/{r.pk}/").status_code, 404)
        self.assertEqual(
            self.client.get("/management/admin_dashboard/").status_code, 302
        )
        self.client.logout()
        for path in [
            "/ai-chat/ask/",
            "/ai-chat/",
            "/test-api-key/",
            "/management/admin_dashboard/",
        ]:
            self.assertEqual(self.client.post(path).status_code, 302)

    def test_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        for path in [
            "/ai-chat/ask/",
            "/test-api-key/",
            "/resume/analyze/1/",
            "/logout/",
        ]:
            self.assertEqual(client.post(path).status_code, 403)

    def test_bad_uploads(self):
        for raw in [b"not pdf", b"%PDF-broken", b"x" * 5242881]:
            self.client.post(
                "/resume/upload/", {"resume_file": SimpleUploadedFile("file.pdf", raw)}
            )
        self.assertFalse(Resume.objects.exists())

    @patch("myproj.views.generate_resume_analysis")
    def test_analysis(self, generate):
        r = self.upload()
        url = f"/resume/analyze/{r.pk}/"
        self.assertContains(self.client.get("/resume/history/"), url)
        self.assertEqual(self.client.get(url).status_code, 405)
        generate.return_value = {"overall_score": 500}
        self.client.post(url)
        self.assertFalse(AIAnalysis.objects.exists())
        generate.return_value = dict(
            overall_score=89,
            technical_score=75,
            ats_score=80,
            job_match_score=65,
            interview_readiness_score=70,
            strengths=["Python"],
            weaknesses=[],
            found_skills=["Python"],
            missing_skills=[],
            job_roles=[],
            learning_priority=[],
            improvement_tips=[],
        )
        self.assertRedirects(self.client.post(url), f"/analysis/{r.pk}/")
        generate.assert_called_with("Python developer", "synthetic-key", "Python")
        self.client.post(url)
        self.assertEqual(generate.call_count, 2)
        self.assertContains(self.client.get(f"/analysis/{r.pk}/"), "Python")
        self.assertContains(self.client.get("/analysis/history/"), "89")
        self.assertEqual(self.client.get(f"/resume/file/{r.pk}/").status_code, 200)
        self.assertEqual(self.client.get("/dashboard/").status_code, 200)
        self.user.is_superuser = True
        self.user.save()
        self.assertNotContains(
            self.client.get("/management/admin_dashboard/"), "synthetic-key"
        )

    @patch("ai_chat.views.generate_chat_response", return_value="Test answer")
    def test_chat(self, generate):
        other = StudentProfile.objects.create(user=User.objects.create_user("other"))
        AIAnalysis.objects.create(
            resume=Resume.objects.create(student=other),
            found_skills="PRIVATE",
            ats_score=1,
            overall_score=1,
            technical_score=1,
        )
        response = self.client.post(
            "/ai-chat/ask/",
            {"question": "What should I learn?"},
            content_type="application/json",
        )
        self.assertEqual(response.json()["answer"], "Test answer")
        prompt, key = generate.call_args.args
        self.assertEqual(key, "synthetic-key")
        self.assertNotIn("PRIVATE", prompt)
        self.assertNotIn(key, prompt)

    @patch("myproj.views.generate_chat_response", side_effect=ValueError("sensitive"))
    def test_error_redaction(self, generate):
        self.assertNotContains(
            self.client.post("/test-api-key/", {"api_key": "example"}), "sensitive"
        )

    @patch("ai_chat.views.generate_chat_response", return_value="Next question")
    def test_interview_history(self, generate):
        path = "/ai-chat/ask/"
        turn = ["Start a mock interview", "Explain a JOIN"]
        payload = {"question": "Combining table rows", "history": [turn]}
        response = self.client.post(path, payload, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Explain a JOIN", generate.call_args.args[0])
        payload["history"] = [turn] * 5
        self.assertEqual(
            self.client.post(
                path, payload, content_type="application/json"
            ).status_code,
            400,
        )
        generate.assert_called_once()

    def test_no_key_and_empty_admin(self):
        self.profile.gemini_api_key = None
        self.profile.save()
        r = self.upload()
        self.assertRedirects(self.client.post(f"/resume/analyze/{r.pk}/"), "/profile/")
        self.assertIn(
            "key",
            self.client.post(
                "/ai-chat/ask/", {"question": "hi"}, content_type="application/json"
            ).json()["answer"],
        )
        self.user.is_superuser = True
        self.user.save()
        self.assertEqual(
            self.client.get("/management/admin_dashboard/").status_code, 200
        )

    @patch("ai_engine.gemini.genai.Client")
    def test_personal_client(self, client):
        from ai_engine.gemini import generate_resume_analysis

        model = client.return_value.__enter__.return_value.models
        model.generate_content.return_value.text = '{"overall_score": 89}'
        self.assertEqual(
            generate_resume_analysis("Python", "test-key", "Django")["overall_score"],
            89,
        )
        self.assertEqual(client.call_args.kwargs["api_key"], "test-key")
        request = model.generate_content.call_args.kwargs
        self.assertNotIn("test-key", request["contents"])
        self.assertEqual(request["config"]["response_mime_type"], "application/json")
