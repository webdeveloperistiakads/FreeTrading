"""Development helper for the Seller Center walkthrough: sets the one time code of a phone to 123456
in the local fake Redis (the real code is only printed by the worker). Never used outside development.
usage: uv run python ../frontend/scripts/seller-real-login.py +8801711000001 login   |   ... clear
"""
import sys

import redis

from app.core.security import hash_otp

r = redis.Redis(host="127.0.0.1", port=6379, decode_responses=True)
if sys.argv[1] == "clear":  # forget the rate limits of the local fake Redis between walkthrough runs
    for k in r.keys("rl:*"):
        r.delete(k)
    raise SystemExit(0)
phone, purpose = sys.argv[1], sys.argv[2]
key = f"otp:{purpose}:{phone}"
if not r.exists(key):
    raise SystemExit("no code was requested for " + phone)
r.hset(key, "code_hash", hash_otp("123456", phone=phone, purpose=purpose))
print("ok")
