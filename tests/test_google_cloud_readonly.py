import pytest

from saada.connectors.google_cloud_readonly import GoogleCloudReadOnlyConnector


class Response:
    def __init__(self, payload):
        self.payload = payload
        self.raised = False

    def raise_for_status(self):
        self.raised = True

    def json(self):
        return self.payload


class Session:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def get(self, url, *, timeout):
        self.calls.append((url, timeout))
        return self.response


def test_reads_only_expected_project_endpoint():
    session = Session(Response({"projectId": "teak-brook-516307-i6", "state": "ACTIVE"}))
    connector = GoogleCloudReadOnlyConnector("teak-brook-516307-i6", session=session)

    result = connector.get_project()

    assert result["state"] == "ACTIVE"
    assert session.calls == [(
        "https://cloudresourcemanager.googleapis.com/v3/projects/teak-brook-516307-i6",
        15,
    )]


@pytest.mark.parametrize("project_id", ["", "../other", "Bad_Project", "x", None])
def test_rejects_invalid_project_id(project_id):
    with pytest.raises(ValueError, match="invalid_google_cloud_project_id"):
        GoogleCloudReadOnlyConnector(project_id, session=Session(Response({})))


def test_rejects_response_for_different_project():
    connector = GoogleCloudReadOnlyConnector(
        "teak-brook-516307-i6",
        session=Session(Response({"projectId": "another-project"})),
    )
    with pytest.raises(ValueError, match="google_cloud_project_mismatch"):
        connector.get_project()


def test_rejects_non_object_response():
    connector = GoogleCloudReadOnlyConnector(
        "teak-brook-516307-i6", session=Session(Response([]))
    )
    with pytest.raises(ValueError, match="invalid_google_cloud_project_response"):
        connector.get_project()
