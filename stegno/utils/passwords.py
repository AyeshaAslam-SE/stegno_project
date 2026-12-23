"""Password helpers: rules checklist, strength label and a strong-password generator."""
import secrets

LOWER = "abcdefghijkmnopqrstuvwxyz"       # no 'l' (looks like 1)
UPPER = "ABCDEFGHJKLMNPQRSTUVWXYZ"        # no 'I' and 'O'
DIGITS = "23456789"                       # no 0/1
SYMBOLS = "!@#$%&*?-_+="
RULES = [("length", "At least 8 characters"), ("lower", "A lowercase letter (a-z)"),
         ("upper", "An uppercase letter (A-Z)"), ("digit", "A number (0-9)"),
         ("symbol", "A special character (! @ # $ % & * ...)")]


def check_rules(pw: str) -> dict:
    return {
        "length": len(pw) >= 8,
        "lower": any(c.islower() for c in pw),
        "upper": any(c.isupper() for c in pw),
        "digit": any(c.isdigit() for c in pw),
        "symbol": any(not c.isalnum() for c in pw),
    }


def strength(pw: str) -> str:
    """'' for empty, else Weak / Fair / Good / Strong."""
    if not pw:
        return ""
    rules = check_rules(pw)
    met = sum(rules.values())
    if met == 5:
        return "Strong" if len(pw) >= 12 else "Good"
    if met == 4 and rules["length"]:
        return "Fair"
    return "Weak"


def generate(length: int = 16) -> str:
    """Random password that always contains lowercase, uppercase, a digit and a symbol."""
    length = max(length, 12)
    chars = [secrets.choice(LOWER), secrets.choice(UPPER), secrets.choice(DIGITS), secrets.choice(SYMBOLS)]
    pool = LOWER + UPPER + DIGITS + SYMBOLS
    chars += [secrets.choice(pool) for _ in range(length - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)
