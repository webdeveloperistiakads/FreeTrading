"""Settings values tests share."""

# a production setup needs a real SMS gateway; this one is never called
GATEWAY = {
    "SMS_PROVIDER": "http",
    "SMS_HTTP_URL": "https://gateway.test/send",
    "SMS_API_KEY": "test-key",
    "SMS_SUCCESS_MATCH": "OK",
}
