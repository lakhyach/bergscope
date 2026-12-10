$ErrorActionPreference = 'Stop'
function Fail([string]$Message) { throw "FAIL: $Message" }
function Need([string]$Name) {
  $value = [Environment]::GetEnvironmentVariable($Name)
  if ([string]::IsNullOrWhiteSpace($value)) { Fail "$Name is required" }
  return $value
}

foreach ($name in @('APP_ENV','APP_ORIGIN','NEXT_PUBLIC_SITE_URL','DATABASE_URL','REDIS_URL','REPORT_SIGNING_KEY','BILLING_PROVIDER','SITE_ADDRESS','TLS_EMAIL')) { $null = Need $name }
if ($env:APP_ENV -ne 'production') { Fail 'APP_ENV must be production' }
foreach ($name in @('APP_ORIGIN','NEXT_PUBLIC_SITE_URL')) {
  $value = [Environment]::GetEnvironmentVariable($name)
  $uri = $null
  if (-not [Uri]::TryCreate($value, [UriKind]::Absolute, [ref]$uri) -or $uri.Scheme -ne 'https' -or $uri.AbsolutePath -ne '/' -or $uri.Query -or $uri.Fragment) { Fail "$name must be a canonical HTTPS origin with no path, query, or fragment" }
}
if ($env:APP_ORIGIN.TrimEnd('/') -ne $env:NEXT_PUBLIC_SITE_URL.TrimEnd('/')) { Fail 'APP_ORIGIN and NEXT_PUBLIC_SITE_URL must be the same canonical origin' }
if ($env:DATABASE_URL -notmatch '^postgres(ql)?://.*[?&]sslmode=(require|verify-ca|verify-full)([&#].*)?$') { Fail 'DATABASE_URL must require PostgreSQL TLS (sslmode=require or stronger)' }
if ($env:REDIS_URL -notmatch '^rediss://') { Fail 'REDIS_URL must use rediss:// TLS' }
if ($env:BILLING_PROVIDER -notin @('stripe','paddle','dodo')) { Fail 'BILLING_PROVIDER must be stripe, paddle, or dodo for a commercial launch' }
if ($env:SITE_ADDRESS -ne ([Uri]$env:APP_ORIGIN).Host) { Fail 'SITE_ADDRESS must match the hostname in APP_ORIGIN' }
if ($env:TLS_EMAIL -notmatch '^\S+@\S+\.\S+$') { Fail 'TLS_EMAIL must be a valid certificate contact address' }
if ($env:GITHUB_CLIENT_ID -or $env:GITHUB_CLIENT_SECRET) { if (-not $env:GITHUB_CLIENT_ID -or -not $env:GITHUB_CLIENT_SECRET) { Fail 'GitHub OAuth requires both client ID and secret' } }
switch ($env:BILLING_PROVIDER) {
  'stripe' { foreach ($n in @('STRIPE_SECRET_KEY','STRIPE_WEBHOOK_SECRET','STRIPE_PRICE_PLATFORM','STRIPE_PRICE_ENTERPRISE')) { $null = Need $n }; if ($env:STRIPE_SECRET_KEY -notlike 'sk_live_*') { Fail 'STRIPE_SECRET_KEY must be a live-mode key for production' } }
  'paddle' { foreach ($n in @('PADDLE_API_KEY','PADDLE_WEBHOOK_SECRET','PADDLE_PRICE_PLATFORM','PADDLE_PRICE_ENTERPRISE')) { $null = Need $n }; if ($env:PADDLE_SANDBOX -ne 'false') { Fail 'PADDLE_SANDBOX must be false for production' } }
  'dodo' { foreach ($n in @('DODO_API_KEY','DODO_WEBHOOK_SECRET','DODO_PRICE_DESIGN_PARTNER','DODO_PRICE_PLATFORM','DODO_PRICE_ENTERPRISE')) { $null = Need $n }; if ($env:DODO_SANDBOX -ne 'false') { Fail 'DODO_SANDBOX must be false for production' } }
}
try { $key = [Convert]::FromBase64String($env:REPORT_SIGNING_KEY) } catch { Fail 'REPORT_SIGNING_KEY must be base64-encoded random Ed25519 private key material' }
if ($key.Length -ne 32 -or (@($key | Sort-Object -Unique).Count -lt 16)) { Fail 'REPORT_SIGNING_KEY must decode to 32 bytes with adequate variation' }
$secretNames = switch ($env:BILLING_PROVIDER) {
  'stripe' { @('STRIPE_SECRET_KEY','STRIPE_WEBHOOK_SECRET') }
  'paddle' { @('PADDLE_API_KEY','PADDLE_WEBHOOK_SECRET') }
  'dodo' { @('DODO_API_KEY','DODO_WEBHOOK_SECRET') }
}
if ($env:GITHUB_CLIENT_SECRET) { $secretNames += 'GITHUB_CLIENT_SECRET' }
foreach ($name in $secretNames) {
  $value = Need $name
  if ($value.Length -lt 24 -or (@($value.ToCharArray() | Sort-Object -Unique).Count -lt 12)) { Fail "$name does not meet minimum secret length/variation checks" }
}
foreach ($name in @('DATABASE_URL','REDIS_URL')) {
  $url = [Uri][Environment]::GetEnvironmentVariable($name)
  $parts = $url.UserInfo -split ':',2
  if ($parts.Count -ne 2) { Fail "$name must contain a username and password credential" }
  $credential = [Uri]::UnescapeDataString($parts[1])
  $classes = @([bool]($credential -cmatch '[A-Z]'), [bool]($credential -cmatch '[a-z]'), [bool]($credential -match '\d'), [bool]($credential -match '[^A-Za-z0-9]') | Where-Object { $_ }).Count
  if ($credential.Length -lt 16 -or (@($credential.ToCharArray() | Sort-Object -Unique).Count -lt 12) -or $classes -lt 3) { Fail "The credential embedded in $name is too short or predictable" }
}
Write-Output 'PASS: production environment, TLS, CORS origin, OAuth pairing, billing configuration, and signing-key format. Secret values were not printed.'
