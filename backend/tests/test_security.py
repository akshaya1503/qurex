from app.core.security import create_access_token, decode_access_token, hash_password, verify_password


def test_password_hashing_verifies_only_matching_password():
    hashed = hash_password("correct horse battery")
    assert hashed != "correct horse battery"
    assert verify_password("correct horse battery", hashed)
    assert not verify_password("incorrect password", hashed)


def test_access_token_contains_subject_and_role():
    claims = decode_access_token(create_access_token("user-123", "customer"))
    assert claims["sub"] == "user-123"
    assert claims["role"] == "customer"
