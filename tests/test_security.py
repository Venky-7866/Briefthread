from backend.app.main import hash_owner_token, owner_token_matches


def test_owner_token_hash_is_one_way_digest():
    token = "test-owner-token"
    digest = hash_owner_token(token)
    assert digest != token
    assert len(digest) == 64


def test_owner_token_matches_only_original_token():
    digest = hash_owner_token("correct-token")
    assert owner_token_matches(digest, "correct-token")
    assert not owner_token_matches(digest, "different-token")
    assert not owner_token_matches("", "correct-token")
