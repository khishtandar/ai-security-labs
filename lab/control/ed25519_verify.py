"""ed25519_verify.py - check an Ed25519 signature (RFC 8032) with Python's standard library only. Written for this course.
The Update button uses it: a new version is installed only if its version file is signed with the release key.
Slow (pure Python, ~50 ms) but small and easy to read; it only ever checks one short file."""
import hashlib

q = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
d = -121665 * pow(121666, q - 2, q) % q
I = pow(2, (q - 1) // 4, q)


def _xrecover(y):
    xx = (y * y - 1) * pow(d * y * y + 1, q - 2, q)
    x = pow(xx, (q + 3) // 8, q)
    if (x * x - xx) % q:
        x = x * I % q
    return q - x if x % 2 else x


By = 4 * pow(5, q - 2, q) % q
B = (_xrecover(By), By, 1, _xrecover(By) * By % q)     # extended coordinates (X, Y, Z, T)


def _add(P, Q):
    A = (P[1] - P[0]) * (Q[1] - Q[0]) % q
    Bv = (P[1] + P[0]) * (Q[1] + Q[0]) % q
    C = 2 * P[3] * Q[3] * d % q
    D = 2 * P[2] * Q[2] % q
    E, F, G, H = Bv - A, D - C, D + C, Bv + A
    return (E * F % q, G * H % q, F * G % q, E * H % q)


def _mul(P, e):
    R = (0, 1, 1, 0)
    while e:
        if e & 1:
            R = _add(R, P)
        P = _add(P, P)
        e >>= 1
    return R


def _decode(b):
    y = int.from_bytes(b, "little") & ((1 << 255) - 1)
    if y >= q:
        raise ValueError("bad point")
    x = _xrecover(y)
    if (x & 1) != (b[31] >> 7):
        x = q - x
    P = (x, y, 1, x * y % q)
    if (-x * x + y * y - 1 - d * x * x * y * y) % q:
        raise ValueError("not on the curve")
    return P


def _eq(P, Q):
    return (P[0] * Q[2] - Q[0] * P[2]) % q == 0 and (P[1] * Q[2] - Q[1] * P[2]) % q == 0


def verify(public_key, message, signature):
    """True only if signature (64 bytes) is a valid Ed25519 signature of message by public_key (32 bytes)."""
    try:
        if len(public_key) != 32 or len(signature) != 64:
            return False
        A, R = _decode(public_key), _decode(signature[:32])
        S = int.from_bytes(signature[32:], "little")
        if S >= L:
            return False
        h = int.from_bytes(hashlib.sha512(signature[:32] + public_key + message).digest(), "little") % L
        return _eq(_mul(B, S), _add(R, _mul(A, h)))
    except Exception:
        return False
