import unittest

from saada.policy import ROLE_ACTIONS, SENSITIVE_ACTIONS, is_allowed


class RolePolicyTests(unittest.TestCase):
    def test_four_membership_roles_have_explicit_least_privilege(self):
        self.assertEqual(
            set(ROLE_ACTIONS),
            {"reader", "operator", "security_reviewer", "tenant_admin"},
        )
        self.assertTrue(is_allowed("reader", "list_tasks"))
        self.assertFalse(is_allowed("reader", "create_task"))
        self.assertTrue(is_allowed("operator", "create_task"))
        self.assertFalse(is_allowed("operator", "review_security"))
        self.assertTrue(is_allowed("security_reviewer", "review_security"))
        self.assertFalse(is_allowed("security_reviewer", "create_task"))
        self.assertTrue(is_allowed("tenant_admin", "create_task"))
        self.assertFalse(is_allowed("tenant_admin", "manage_memberships"))

    def test_sensitive_actions_are_denied_for_every_role(self):
        for role in ROLE_ACTIONS:
            for action in SENSITIVE_ACTIONS:
                with self.subTest(role=role, action=action):
                    self.assertFalse(is_allowed(role, action))

    def test_unknown_roles_and_actions_fail_closed(self):
        self.assertFalse(is_allowed("unknown", "list_tasks"))
        self.assertFalse(is_allowed("tenant_admin", "unknown_action"))


if __name__ == "__main__":
    unittest.main()
