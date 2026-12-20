"""Unit and API tests for the LinkedIn Bio Generator."""

from __future__ import annotations

import unittest

from app import create_app
from generator import LINKEDIN_BIO_MAX, LINKEDIN_HEADLINE_MAX, generate_package, validate_and_parse_request


class LinkedInBioGeneratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_index_loads(self) -> None:
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"LinkedIn Bio Generator", res.data)

    def test_health_endpoint(self) -> None:
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("engine", data)
        self.assertIn("mode", data["engine"])

    def test_presets_endpoint(self) -> None:
        res = self.client.get("/api/presets")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertGreaterEqual(len(data["presets"]), 3)

    def test_generate_validation_errors(self) -> None:
        res = self.client.post("/api/generate", json={"role": "", "industry": ""})
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertIn("role", data["field_errors"])
        self.assertIn("industry", data["field_errors"])

    def test_custom_cta_validation(self) -> None:
        res = self.client.post(
            "/api/generate",
            json={
                "role": "Backend Engineer",
                "industry": "FinTech",
                "cta_type": "custom",
                "custom_cta": "",
            },
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("custom_cta", res.get_json()["field_errors"])

    def test_generate_success_and_limits(self) -> None:
        payload = {
            "name": "Priya Nair",
            "role": "Full-Stack Engineer",
            "industry": "SaaS",
            "stage": "mid",
            "skills": ["React", "Python", "AWS", "PostgreSQL"],
            "achievements": "Reduced latency by 45%\nShipped billing redesign for 50k users",
            "tone": "bold",
            "format": "psv",
            "length": "medium",
            "perspective": "first",
            "emoji_level": "subtle",
            "cta_type": "open_to_roles",
            "keywords": "Microservices, CI/CD",
        }
        res = self.client.post("/api/generate", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(len(data["bios"]), 3)
        self.assertEqual(len(data["headlines"]), 3)
        for bio in data["bios"]:
            self.assertLessEqual(len(bio["text"]), LINKEDIN_BIO_MAX)
            self.assertGreater(bio["score"]["total"], 50)
        for headline in data["headlines"]:
            self.assertLessEqual(len(headline["text"]), LINKEDIN_HEADLINE_MAX)

    def test_third_person_and_no_emoji(self) -> None:
        req, errors = validate_and_parse_request(
            {
                "name": "Alex",
                "role": "Product Manager",
                "industry": "HealthTech",
                "perspective": "third",
                "emoji_level": "none",
                "length": "short",
            }
        )
        self.assertFalse(errors)
        assert req is not None
        result = generate_package(req)
        self.assertIn("Alex", result["bios"][0]["text"])
        self.assertNotIn("✨", result["bios"][0]["text"])
        self.assertNotIn("→", result["bios"][0]["text"])

    def test_score_endpoint(self) -> None:
        res = self.client.post(
            "/api/score",
            json={
                "text": "I build scalable Python APIs that cut latency by 40%.\n\n• Led 3 major launches\n\nReach out via DM to connect!",
                "role": "Engineer",
                "industry": "Tech",
                "skills": ["Python"],
            },
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertGreaterEqual(data["score"]["total"], 70)

    def test_invalid_json_returns_400(self) -> None:
        res = self.client.post(
            "/api/generate",
            data="not json",
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 400)


if __name__ == "__main__":
    unittest.main()
