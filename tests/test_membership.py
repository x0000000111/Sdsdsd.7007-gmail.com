import unittest
from uuid import uuid4

from saada.membership import ActiveMembershipResolver, MembershipResolutionError


class MembershipResolverTests(unittest.TestCase):
    def setUp(self):
        self.tenant_id = str(uuid4())
        self.subject = "firebase-subject-123"

    def test_resolves_one_active_authoritative_membership(self):
        resolver = ActiveMembershipResolver(lambda subject: [{
            "tenant_id": self.tenant_id,
            "subject_id": subject,
            "role": "operator",
            "active": True,
        }])
        result = resolver.resolve({"sub": self.subject})
        self.assertEqual(result, {
            "tenant_id": self.tenant_id,
            "subject_id": self.subject,
            "role": "operator",
        })

    def test_rejects_missing_or_invalid_verified_subject(self):
        resolver = ActiveMembershipResolver(lambda subject: [])
        for claims in ({}, {"sub": ""}, {"sub": "x" * 257}):
            with self.subTest(claims=claims):
                with self.assertRaises(MembershipResolutionError):
                    resolver.resolve(claims)

    def test_rejects_zero_or_multiple_active_memberships(self):
        none = ActiveMembershipResolver(lambda subject: [])
        many = ActiveMembershipResolver(lambda subject: [
            {"tenant_id": str(uuid4()), "subject_id": subject,
             "role": "reader", "active": True},
            {"tenant_id": str(uuid4()), "subject_id": subject,
             "role": "operator", "active": True},
        ])
        for resolver in (none, many):
            with self.assertRaises(MembershipResolutionError):
                resolver.resolve({"sub": self.subject})

    def test_rejects_inactive_membership(self):
        resolver = ActiveMembershipResolver(lambda subject: [{
            "tenant_id": self.tenant_id, "subject_id": subject,
            "role": "operator", "active": False,
        }])
        with self.assertRaises(MembershipResolutionError):
            resolver.resolve({"sub": self.subject})

    def test_rejects_subject_mismatch_and_invalid_role(self):
        mismatch = ActiveMembershipResolver(lambda subject: [{
            "tenant_id": self.tenant_id, "subject_id": "another-user",
            "role": "operator", "active": True,
        }])
        bad_role = ActiveMembershipResolver(lambda subject: [{
            "tenant_id": self.tenant_id, "subject_id": subject,
            "role": "owner", "active": True,
        }])
        for resolver in (mismatch, bad_role):
            with self.assertRaises(MembershipResolutionError):
                resolver.resolve({"sub": self.subject})

    def test_rejects_invalid_tenant_and_lookup_failure(self):
        invalid_tenant = ActiveMembershipResolver(lambda subject: [{
            "tenant_id": "not-a-uuid", "subject_id": subject,
            "role": "reader", "active": True,
        }])
        lookup_failure = ActiveMembershipResolver(
            lambda subject: (_ for _ in ()).throw(RuntimeError("db unavailable"))
        )
        for resolver in (invalid_tenant, lookup_failure):
            with self.assertRaises(MembershipResolutionError):
                resolver.resolve({"sub": self.subject})


if __name__ == "__main__":
    unittest.main()
