"""Tests for SAADA's declarative, non-executing agent roles."""

import unittest

from saada.agents import authorize_agent_action, get_agent, list_agents


class AgentRegistryTests(unittest.TestCase):
    def test_registry_has_unique_ids_and_immutable_scopes(self):
        agents = list_agents()
        ids = [agent.agent_id for agent in agents]
        self.assertEqual(len(ids), len(set(ids)))
        for agent in agents:
            self.assertIsInstance(agent.allowed_actions, frozenset)

    def test_known_agent_can_use_only_its_declared_local_scope(self):
        self.assertTrue(authorize_agent_action("discovery", "status.read").allowed)
        denied = authorize_agent_action("discovery", "task.plan")
        self.assertFalse(denied.allowed)
        self.assertEqual(denied.reason, "agent_scope_denied")

    def test_all_roles_deny_cloud_and_privileged_actions(self):
        for agent in list_agents():
            for action in (
                "cloud.inventory.read",
                "cloud.iam.change",
                "cloud.deploy",
                "approval.grant",
                "data.delete",
                "agent.execute",
            ):
                with self.subTest(agent=agent.agent_id, action=action):
                    decision = authorize_agent_action(agent.agent_id, action)
                    self.assertFalse(decision.allowed)

    def test_unknown_agent_is_denied(self):
        self.assertIsNone(get_agent("not-a-real-agent"))
        decision = authorize_agent_action("not-a-real-agent", "status.read")
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason, "unknown_agent")

    def test_invalid_action_is_denied(self):
        decision = authorize_agent_action("discovery", "")
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason, "invalid_action")


if __name__ == "__main__":
    unittest.main()
