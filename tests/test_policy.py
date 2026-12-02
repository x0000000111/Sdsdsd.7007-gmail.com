import unittest

from saada.policy import is_allowed


class RolePolicyTests(unittest.TestCase):
    def test_reader_is_read_only(self):
        self.assertTrue(is_allowed("reader", "list_tasks"))
        self.assertFalse(is_allowed("reader", "create_task"))
        self.assertFalse(is_allowed("reader", "transition_task"))

    def test_operator_can_create_and_transition_tasks(self):
        self.assertTrue(is_allowed("operator", "create_task"))
        self.assertTrue(is_allowed("operator", "transition_task"))
        self.assertFalse(is_allowed("operator", "deploy"))

    def test_security_reviewer_does_not_mutate_tasks(self):
        self.assertTrue(is_allowed("security_reviewer", "review_security"))
        self.assertFalse(is_allowed("security_reviewer", "transition_task"))

    def test_tenant_admin_has_explicit_task_permissions_only(self):
        self.assertTrue(is_allowed("tenant_admin", "create_task"))
        self.assertTrue(is_allowed("tenant_admin", "transition_task"))
        self.assertFalse(is_allowed("tenant_admin", "manage_memberships"))
        self.assertFalse(is_allowed("tenant_admin", "change_iam"))

    def test_unknown_and_malformed_inputs_fail_closed(self):
        self.assertFalse(is_allowed("unknown", "list_tasks"))
        self.assertFalse(is_allowed(None, "list_tasks"))
        self.assertFalse(is_allowed("operator", None))


if __name__ == "__main__":
    unittest.main()
