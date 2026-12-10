#!/usr/bin/env sh
set -eu

fail() { printf 'FAIL: %s\n' "$1" >&2; exit 1; }
need() { eval 'value=${'"$1"'-}'; [ -n "$value" ] || fail "$1 is required"; }

for name in APP_ENV APP_ORIGIN NEXT_PUBLIC_SITE_URL DATABASE_URL REDIS_URL REPORT_SIGNING_KEY BILLING_PROVIDER SITE_ADDRESS TLS_EMAIL; do need "$name"; done
[ "$APP_ENV" = production ] || fail 'APP_ENV must be production'
case "$APP_ORIGIN" in https://*) ;; *) fail 'APP_ORIGIN must use HTTPS';; esac
case "$NEXT_PUBLIC_SITE_URL" in https://*) ;; *) fail 'NEXT_PUBLIC_SITE_URL must use HTTPS';; esac
[ "$APP_ORIGIN" = "$NEXT_PUBLIC_SITE_URL" ] || fail 'APP_ORIGIN and NEXT_PUBLIC_SITE_URL must be the same canonical origin'
case "$DATABASE_URL" in postgresql://*|postgres://*) ;; *) fail 'DATABASE_URL must be a PostgreSQL URL';; esac
printf '%s' "$DATABASE_URL" | grep -Eiq '([?&]sslmode=(require|verify-ca|verify-full))' || fail 'DATABASE_URL must require TLS (sslmode=require or stronger)'
case "$REDIS_URL" in rediss://*) ;; *) fail 'REDIS_URL must use rediss:// TLS';; esac
[ "$BILLING_PROVIDER" = stripe ] || [ "$BILLING_PROVIDER" = paddle ] || [ "$BILLING_PROVIDER" = dodo ] || fail 'BILLING_PROVIDER must be stripe, paddle, or dodo for a commercial launch'

if [ -n "${GITHUB_CLIENT_ID:-}" ] || [ -n "${GITHUB_CLIENT_SECRET:-}" ]; then
  [ -n "${GITHUB_CLIENT_ID:-}" ] && [ -n "${GITHUB_CLIENT_SECRET:-}" ] || fail 'GitHub OAuth requires both client ID and secret'
fi
case "$BILLING_PROVIDER" in
  stripe) for name in STRIPE_SECRET_KEY STRIPE_WEBHOOK_SECRET STRIPE_PRICE_PLATFORM STRIPE_PRICE_ENTERPRISE; do need "$name"; done; case "$STRIPE_SECRET_KEY" in sk_live_*) ;; *) fail 'STRIPE_SECRET_KEY must be a live-mode key for production';; esac ;;
  paddle) for name in PADDLE_API_KEY PADDLE_WEBHOOK_SECRET PADDLE_PRICE_PLATFORM PADDLE_PRICE_ENTERPRISE; do need "$name"; done; [ "${PADDLE_SANDBOX:-true}" = false ] || fail 'PADDLE_SANDBOX must be false for production' ;;
  dodo) for name in DODO_API_KEY DODO_WEBHOOK_SECRET DODO_PRICE_DESIGN_PARTNER DODO_PRICE_PLATFORM DODO_PRICE_ENTERPRISE; do need "$name"; done; [ "${DODO_SANDBOX:-true}" = false ] || fail 'DODO_SANDBOX must be false for production' ;;
esac

PYTHON=$(command -v python3 || command -v python || true)
[ -n "$PYTHON" ] || fail 'Python 3 is required for entropy and URL validation'
"$PYTHON" - <<'PY'
import base64, os, sys
from urllib.parse import urlsplit, unquote
for name in ("APP_ORIGIN", "NEXT_PUBLIC_SITE_URL"):
    u = urlsplit(os.environ[name])
    if u.scheme != "https" or not u.hostname or u.path not in ("", "/") or u.query or u.fragment or u.username:
        sys.exit(f"FAIL: {name} must be a canonical HTTPS origin without path, query, or credentials")
if urlsplit(os.environ["APP_ORIGIN"]).netloc.lower() != urlsplit(os.environ["NEXT_PUBLIC_SITE_URL"]).netloc.lower():
    sys.exit("FAIL: CORS origin and web origin differ")
if os.environ["SITE_ADDRESS"].lower() != urlsplit(os.environ["APP_ORIGIN"]).hostname.lower():
    sys.exit("FAIL: SITE_ADDRESS must match the hostname in APP_ORIGIN")
if "@" not in os.environ["TLS_EMAIL"]:
    sys.exit("FAIL: TLS_EMAIL must be a valid certificate contact address")
secret_names = ["REPORT_SIGNING_KEY"]
secret_names += {"stripe": ["STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET"], "paddle": ["PADDLE_API_KEY", "PADDLE_WEBHOOK_SECRET"], "dodo": ["DODO_API_KEY", "DODO_WEBHOOK_SECRET"]}[os.environ["BILLING_PROVIDER"]]
if os.environ.get("GITHUB_CLIENT_SECRET"): secret_names.append("GITHUB_CLIENT_SECRET")
def strong(value): return len(value) >= 24 and len(set(value)) >= 12
for name in secret_names:
    if not strong(os.environ[name]): sys.exit(f"FAIL: {name} does not meet the minimum secret length/variation check")
for name in ("DATABASE_URL", "REDIS_URL"):
    password = unquote(urlsplit(os.environ[name]).password or "")
    classes = sum((any(c.isupper() for c in password), any(c.islower() for c in password), any(c.isdigit() for c in password), any(not c.isalnum() for c in password)))
    if len(password) < 16 or len(set(password)) < 12 or classes < 3:
        sys.exit(f"FAIL: the credential embedded in {name} is too short or predictable")
try:
    key = base64.b64decode(os.environ["REPORT_SIGNING_KEY"], validate=True)
except Exception:
    sys.exit("FAIL: REPORT_SIGNING_KEY must be base64-encoded random Ed25519 private key material")
if len(key) != 32 or len(set(key)) < 16:
    sys.exit("FAIL: REPORT_SIGNING_KEY must decode to 32 bytes with adequate variation")
print("PASS: signing key is 32 bytes; secret material was not printed")
PY
printf 'PASS: production environment, TLS, CORS origin, OAuth pairing, and billing configuration\n'
