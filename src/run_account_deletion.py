from account_deletion_service import LearnerAccount, service_from_environment


def main() -> None:
    user_id = __import__("os").environ.get("INFRAI_USER_ID", "demo-learner")
    account = LearnerAccount(
        user_id=user_id,
        email="learner@example.test",
        course_ids=("course-writing-101",),
        deadlines={"course-writing-101": "2026-12-01"},
    )
    receipt = service_from_environment().delete(account)
    print({"user_id": receipt.user_id, "sessions": receipt.revoked_session_ids, "key_revoked": receipt.revoked_key_id})


if __name__ == "__main__":
    main()
