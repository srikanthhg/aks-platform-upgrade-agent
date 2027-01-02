import unittest

from pydantic import ValidationError

from api.models import StartWorkflowRequest


class RequestModelTests(unittest.TestCase):
    def test_accepts_safe_payload_and_defaults_to_dry_run(self):
        request = StartWorkflowRequest(
            resource_group="rg-test",
            cluster_name="aks-test",
            target_version="1.32.7",
        )
        self.assertTrue(request.dry_run)
        self.assertEqual(request.max_surge, "33%")

    def test_rejects_invalid_version(self):
        with self.assertRaises(ValidationError):
            StartWorkflowRequest(resource_group="rg-test", cluster_name="aks-test", target_version="latest")

    def test_rejects_command_like_cluster_name(self):
        with self.assertRaises(ValidationError):
            StartWorkflowRequest(resource_group="rg-test", cluster_name="aks;rm", target_version="1.32.7")

    def test_rejects_invalid_subscription_id(self):
        with self.assertRaises(ValidationError):
            StartWorkflowRequest(
                resource_group="rg-test",
                cluster_name="aks-test",
                target_version="1.32.7",
                subscription_id="not-a-guid",
            )

    def test_rejects_max_surge_over_one_hundred(self):
        with self.assertRaises(ValidationError):
            StartWorkflowRequest(
                resource_group="rg-test",
                cluster_name="aks-test",
                target_version="1.32.7",
                max_surge="101%",
            )

    def test_rejects_zero_max_surge(self):
        with self.assertRaises(ValidationError):
            StartWorkflowRequest(
                resource_group="rg-test",
                cluster_name="aks-test",
                target_version="1.32.7",
                max_surge="0%",
            )

    def test_accepts_integer_and_percentage_max_surge(self):
        for value in ("1", "33%", "100%"):
            request = StartWorkflowRequest(
                resource_group="rg-test",
                cluster_name="aks-test",
                target_version="1.32.7",
                max_surge=value,
            )
            self.assertEqual(request.max_surge, value)
