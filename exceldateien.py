import hashlib
import itertools

def hash_password(password: str, salt: str = "") -> str:
    text = salt + password
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def main() -> None:
    for digits in itertools.product("0123456789", repeat=4):
        number_string = "".join(digits)
        digest = hash_password(number_string)
        print((number_string):(digest))