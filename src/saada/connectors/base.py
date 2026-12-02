"""Read-only connector contract. Mutating methods fail closed."""
class ReadOnlyConnector:
    name = "unconfigured"

    def health(self):
        return {"connector": self.name, "configured": False, "mode": "read_only"}

    def read(self, resource):
        raise NotImplementedError("connector_not_configured")

    def write(self, resource, payload):
        raise PermissionError("external_writes_disabled_by_default")
