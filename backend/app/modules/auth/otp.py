"""One time codes in Redis (never in the database).

Phase: 2

  otp:{purpose}:{phone}   hash with  code_hash, attempts, created   expires after 5 minutes
  otp_block:{phone}       exists while the phone is blocked (10 minutes after 5 wrong codes)

Only a keyed hash of the code is stored. A code works once.
"""

import time
from typing import cast

from redis.exceptions import RedisError

from app.core.errors import AppError
from app.core.redis import get_redis
from app.core.security import generate_otp, hash_otp, otp_matches
from app.modules.auth.exceptions import (
    OTP_BLOCK_MINUTES,
    CodeExpired,
    TooManyTries,
    WrongCode,
)

OTP_TTL_SECONDS = 5 * 60
MAX_ATTEMPTS = 5
BLOCK_SECONDS = OTP_BLOCK_MINUTES * 60


def _key(purpose: str, phone: str) -> str:
    return f"otp:{purpose}:{phone}"


def _block_key(phone: str) -> str:
    return f"otp_block:{phone}"


def _unavailable(exc: RedisError) -> AppError:
    return AppError("service_unavailable", "Please try again in a moment.", 503)


class OtpStore:
    async def ensure_not_blocked(self, phone: str) -> None:
        try:
            ttl = await get_redis(patient=True).ttl(_block_key(phone))
        except RedisError as exc:
            raise _unavailable(exc) from exc
        if ttl and ttl > 0:
            raise TooManyTries(ttl)

    async def issue(self, purpose: str, phone: str) -> str:
        """Make a new code (replacing any older one) and return it so it can be texted."""
        code = generate_otp()
        key = _key(purpose, phone)
        try:
            redis = get_redis(patient=True)
            async with redis.pipeline(transaction=True) as pipe:
                pipe.delete(key)
                pipe.hset(
                    key,
                    mapping={
                        "code_hash": hash_otp(code, phone=phone, purpose=purpose),
                        "attempts": 0,
                        "created": int(time.time()),
                    },
                )
                pipe.expire(key, OTP_TTL_SECONDS)
                await pipe.execute()
        except RedisError as exc:
            raise _unavailable(exc) from exc
        return code

    async def check(self, purpose: str, phone: str, code: str, *, consume: bool = True) -> None:
        """Pass silently when the code is right (and use it up unless consume=False).

        Wrong tries always count, so peeking cannot be used to guess more than 5 times."""
        await self.ensure_not_blocked(phone)
        key = _key(purpose, phone)
        try:
            redis = get_redis(patient=True)
            stored = cast(dict[str, str], await redis.hgetall(key))
            if not stored:
                raise CodeExpired
            if otp_matches(code, stored["code_hash"], phone=phone, purpose=purpose):
                if consume:
                    await redis.delete(key)
                return
            attempts = int(await redis.hincrby(key, "attempts", 1))
            if attempts >= MAX_ATTEMPTS:
                await redis.delete(key)
                await redis.set(_block_key(phone), "1", ex=BLOCK_SECONDS)
                raise TooManyTries
            raise WrongCode(MAX_ATTEMPTS - attempts)
        except RedisError as exc:
            raise _unavailable(exc) from exc
