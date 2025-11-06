import pytest
from unittest.mock import patch, MagicMock

# Import the functions to test
from src.auth.password_hasher import (
    hash_password,
    verify_password,
    password_needs_rehash,
    pwd_context, # Import context for testing rehash
    _apply_pepper
)

# --- Test Data ---

TEST_PASSWORD = "Str0ngP@sswOrd!"
TEST_PEPPER = "SuperSecr3tPepperVa1ue"
WRONG_PASSWORD = "WrongP@sswOrd!"
WRONG_PEPPER = "DifferentPepper"
EMPTY_PASSWORD = ""

# --- Helper to generate a hash with specific scheme ---
def generate_bcrypt_hash(password: str, pepper: str | None = None):
    """Generates a bcrypt hash explicitly for testing rehash."""
    context = pwd_context.copy(default="bcrypt")
    return context.hash(_apply_pepper(password, pepper))

# --- Test Cases ---

# == Pepper Application ==

def test_apply_pepper_with_pepper():
    assert _apply_pepper("pass", "pep") == "passpep"

def test_apply_pepper_without_pepper():
    assert _apply_pepper("pass", None) == "pass"
    assert _apply_pepper("pass", "") == "pass"

# == Hashing ==

def test_hash_password_no_pepper():
    """Test hashing without a pepper."""
    hashed = hash_password(TEST_PASSWORD)
    assert hashed is not None
    assert isinstance(hashed, str)
    # Check if the default scheme (argon2) is likely used
    assert hashed.startswith("$argon2")
    # Verify against itself (without pepper)
    assert verify_password(TEST_PASSWORD, hashed) is True
    # Verify fails with wrong password
    assert verify_password(WRONG_PASSWORD, hashed) is False

def test_hash_password_with_pepper():
    """Test hashing with a pepper."""
    hashed = hash_password(TEST_PASSWORD, pepper=TEST_PEPPER)
    assert hashed is not None
    assert isinstance(hashed, str)
    assert hashed.startswith("$argon2")
    # Verify against itself (with correct pepper)
    assert verify_password(TEST_PASSWORD, hashed, pepper=TEST_PEPPER) is True
    # Verify fails with wrong password (correct pepper)
    assert verify_password(WRONG_PASSWORD, hashed, pepper=TEST_PEPPER) is False
    # Verify fails with correct password but WRONG pepper
    assert verify_password(TEST_PASSWORD, hashed, pepper=WRONG_PEPPER) is False
    # Verify fails with correct password but NO pepper
    assert verify_password(TEST_PASSWORD, hashed, pepper=None) is False

def test_hash_password_empty_raises_error():
    """Test that hashing an empty password raises ValueError."""
    with pytest.raises(ValueError, match="Password cannot be empty"):
        hash_password(EMPTY_PASSWORD)
    with pytest.raises(ValueError, match="Password cannot be empty"):
        hash_password(EMPTY_PASSWORD, pepper=TEST_PEPPER)

# == Verification ==

def test_verify_password_correct_no_pepper():
    hashed = hash_password(TEST_PASSWORD)
    assert verify_password(TEST_PASSWORD, hashed) is True

def test_verify_password_correct_with_pepper():
    hashed = hash_password(TEST_PASSWORD, pepper=TEST_PEPPER)
    assert verify_password(TEST_PASSWORD, hashed, pepper=TEST_PEPPER) is True

def test_verify_password_incorrect_no_pepper():
    hashed = hash_password(TEST_PASSWORD)
    assert verify_password(WRONG_PASSWORD, hashed) is False

def test_verify_password_incorrect_with_pepper():
    hashed = hash_password(TEST_PASSWORD, pepper=TEST_PEPPER)
    assert verify_password(WRONG_PASSWORD, hashed, pepper=TEST_PEPPER) is False

def test_verify_password_correct_password_wrong_pepper():
    hashed = hash_password(TEST_PASSWORD, pepper=TEST_PEPPER)
    assert verify_password(TEST_PASSWORD, hashed, pepper=WRONG_PEPPER) is False

def test_verify_password_correct_password_missing_pepper():
    hashed = hash_password(TEST_PASSWORD, pepper=TEST_PEPPER)
    assert verify_password(TEST_PASSWORD, hashed, pepper=None) is False

def test_verify_password_empty_password():
    hashed = hash_password(TEST_PASSWORD)
    assert verify_password(EMPTY_PASSWORD, hashed) is False

def test_verify_password_empty_hash():
    assert verify_password(TEST_PASSWORD, "") is False

def test_verify_password_none_inputs():
    hashed = hash_password(TEST_PASSWORD)
    assert verify_password(None, hashed) is False
    assert verify_password(TEST_PASSWORD, None) is False

def test_verify_password_invalid_hash_format():
    """Test verifying against a hash not recognized by the context."""
    assert verify_password(TEST_PASSWORD, "invalid_hash_string") is False

def test_verify_password_corrupted_hash():
    """Test verifying against a potentially corrupted but prefix-matching hash."""
    # Generate a valid hash, then slightly alter it
    hashed = hash_password(TEST_PASSWORD)
    corrupted_hash = hashed[:-5] + "XXXXX"
    # Passlib verify should ideally handle this gracefully (return False)
    assert verify_password(TEST_PASSWORD, corrupted_hash) is False


# == Rehash Check ==

def test_password_needs_rehash_current_scheme():
    """Test that a hash using the current default scheme doesn't need rehash."""
    current_hash = hash_password(TEST_PASSWORD)
    assert password_needs_rehash(current_hash) is False

def test_password_needs_rehash_old_scheme():
    """Test that a hash using an older scheme (bcrypt) needs rehash."""
    old_hash = generate_bcrypt_hash(TEST_PASSWORD)
    # Ensure it's actually a bcrypt hash for the test setup
    assert old_hash.startswith("$2b$")
    # The context is configured with argon2 as default and bcrypt as deprecated="auto"
    assert password_needs_rehash(old_hash) is True

def test_password_needs_rehash_old_scheme_with_pepper():
    """Test rehash check with pepper and old scheme."""
    # Note: rehash check doesn't actually use the pepper, it just checks the hash format
    old_hash = generate_bcrypt_hash(TEST_PASSWORD, pepper=TEST_PEPPER)
    assert old_hash.startswith("$2b$")
    assert password_needs_rehash(old_hash) is True

def test_password_needs_rehash_invalid_hash():
    """Test that an invalid/unknown hash doesn't need rehash."""
    assert password_needs_rehash("not_a_real_hash") is False

def test_password_needs_rehash_empty_hash():
    assert password_needs_rehash("") is False

def test_password_needs_rehash_none_hash():
    assert password_needs_rehash(None) is False

# == Integration-like (Hashing and Verifying) ==

@pytest.mark.parametrize(
    "password, pepper",
    [
        ("simplepassword", None),
        ("P@sswOrdWith$ymbols", None),
        ("anotherOne", "somePepperValue123"),
        ("~!@#$%^&*()_+=-`", "~!@#$%^&*()_+=-`") # Using pepper same as password
    ]
)
def test_hash_verify_cycle(password, pepper):
    """Test that hashing and then verifying the same password works."""
    hashed = hash_password(password, pepper=pepper)
    assert verify_password(password, hashed, pepper=pepper) is True
    # Verify fails with wrong password
    assert verify_password(password + "_wrong", hashed, pepper=pepper) is False
    # Verify fails with wrong pepper (if pepper was used)
    if pepper:
        assert verify_password(password, hashed, pepper=pepper + "_wrong") is False
        assert verify_password(password, hashed, pepper=None) is False
    else:
        # Verify still fails if a pepper is incorrectly supplied during verify
        assert verify_password(password, hashed, pepper="random_pepper") is False 