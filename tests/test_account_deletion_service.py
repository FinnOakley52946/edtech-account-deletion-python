from account_deletion_service import InfraiClient, LearnerAccount, LearningAccountDeletion


class FakeClient(InfraiClient):
    def __init__(self) -> None:
        super().__init__("test-key")
        self.calls: list[tuple[str, str]] = []

    def list_sessions(self, user_id: str) -> list[str]:
        self.calls.append(("list", user_id))
        return ["session-a", "session-b"]

    def revoke_session(self, session_id: str) -> None:
        self.calls.append(("session", session_id))

    def revoke_key(self, key_id: str) -> None:
        self.calls.append(("key", key_id))


def test_deletion_revokes_every_session_and_the_account_key_before_local_removal() -> None:
    client = FakeClient()
    workflow = LearningAccountDeletion(client, {"learner-7": "key-7"})

    receipt = workflow.delete(LearnerAccount("learner-7", "learner@example.test"))

    assert receipt.local_records_removed is True
    assert receipt.revoked_session_ids == ("session-a", "session-b")
    assert client.calls == [("list", "learner-7"), ("session", "session-a"), ("session", "session-b"), ("key", "key-7")]
