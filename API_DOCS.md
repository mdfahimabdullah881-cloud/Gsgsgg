# Reseller API v1 - inbox rental (email OTP): reference for AI agents

> Rent real @gmail.com / @icloud.com inboxes and read the verification codes they receive.
> This file alone is enough to integrate it. Base URL: `https://YOUR-BOT-URL/v1`

## Quick start for agents

- Base URL: `https://YOUR-BOT-URL/v1`
- Auth: header `Authorization: Bearer <API_KEY>` (or query `?api_key=<API_KEY>`). Keys start with `kc_`. Keep it server-side.
- Every response is JSON: success `{"success": true, "data": ...}`, error `{"success": false, "error": {"code": "...", "message": "...", "retryable": false, "retryAfterSec": null}}`. Branch on `error.code`. If `error.retryable` is true, wait `error.retryAfterSec` seconds and retry.
- Money is an integer in the platform currency. Times are unix seconds.
- Prices you see in `GET /v1/services` are YOUR reseller prices. Your balance is topped up by the platform admin.

Typical flow:

1. `GET /v1/services` -> pick a service `code` and a `domain` from `offers[]` (stock > 0).
2. `POST /v1/orders` with a NEW `Idempotency-Key` (UUID) -> `data[]` = orders with `orderId` and `email`. Type that email into the target website. `quantity` is a maximum: fewer orders than requested => a top-level `partial` field says how many are missing; wait `partial.reason.retryAfterSec` seconds and request the rest with a new key.
3. Poll `GET /v1/orders/{orderId}` every 3-5 s. When `status` is `completed`, the newest code is `otp[otp.length - 1].code`.
4. If no code arrives in time the order cancels itself and your balance is refunded 100% (`status` = `cancelled`). To give up earlier: `POST /v1/orders/{id}/cancel` (only before the first code).
5. Need another code on the same inbox? Keep polling `GET /v1/orders/{id}` (new codes are appended to `otp[]`), or call `POST /v1/orders/{id}/next-code`.

Minimal Python client:

```python
import time, uuid, requests

API = "https://YOUR-BOT-URL/v1"
H = {"Authorization": "Bearer kc_xxx..."}

r = requests.post(f"{API}/orders", headers={**H, "Idempotency-Key": str(uuid.uuid4())},
                  json={"service": "fb", "quantity": 1, "domain": "gmail.com"}, timeout=60)
body = r.json()
if not body["success"]:
    raise SystemExit(f'{r.status_code} {body["error"]["code"]}: {body["error"]["message"]}')
order = body["data"][0]
print("email:", order["email"])

while True:
    o = requests.get(f"{API}/orders/{order['orderId']}", headers=H, timeout=30).json()["data"]
    if o["status"] == "completed":
        print("code:", o["otp"][-1]["code"])
        break
    if o["status"] == "cancelled":
        print("no code - refunded")
        break
    time.sleep(4)
```

## Endpoint summary

| Method | Path | Purpose | Idempotency-Key |
|---|---|---|---|
| GET | `/v1/balance` | Your balance | - |
| GET | `/v1/services` | Services with your price and stock per domain (offers[]) | - |
| POST | `/v1/orders` | Rent inboxes (charged immediately) | required |
| GET | `/v1/orders/{id}` | Order details + every code received (otp[]) - poll this | - |
| GET | `/v1/orders` | Your latest 100 orders | - |
| POST | `/v1/orders/{id}/cancel` | Cancel before the first code - 100% refund | - |
| POST | `/v1/orders/{id}/next-code` | Ask for another code on the same inbox | - |

## Endpoints

### GET /v1/balance

```bash
curl "https://YOUR-BOT-URL/v1/balance" -H "Authorization: Bearer kc_xxx..."
```

```json
{ "success": true, "data": { "balance": 2500 } }
```

### GET /v1/services

```json
{
  "success": true,
  "data": [
    {
      "code": "fb",
      "name": "Facebook",
      "price": 12,
      "stock": 88,
      "icloud": { "price": 20, "stock": 10 },
      "offers": [
        { "domain": "gmail.com", "price": 12, "stock": 88 },
        { "domain": "icloud.com", "price": 20, "stock": 10 }
      ]
    }
  ]
}
```

`price`/`stock` describe the gmail.com inbox. `icloud` is null when the service has no iCloud inbox. A product with `stock` = 0 cannot be rented right now.

### POST /v1/orders

Body: `service` (string, required), `quantity` (1-50, default 1, a maximum), `domain` (`gmail.com` default or `icloud.com`). Header `Idempotency-Key: <new UUID per order>` is REQUIRED. If the request times out, resend with the SAME key; the original response is returned and no duplicate order is created. Set your client timeout to about 15-60 seconds.

```bash
curl -X POST "https://YOUR-BOT-URL/v1/orders" \
  -H "Authorization: Bearer kc_xxx..." \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $(uuidgen)" \
  -d '{"service":"fb","quantity":1,"domain":"gmail.com"}'
```

```json
{
  "success": true,
  "data": [
    { "orderId": "Q3vX9kL2mP0aB7cD", "email": "user123@gmail.com", "domain": "gmail.com", "service": "fb", "price": 12, "status": "waiting_code" }
  ]
}
```

Partial delivery: if stock runs out midway, you get HTTP 200 with fewer orders and a top-level `partial` = `{requested, delivered, missing, reason}`; you are charged only for delivered orders.

### GET /v1/orders/{id}

```json
{
  "success": true,
  "data": {
    "orderId": "Q3vX9kL2mP0aB7cD", "service": "Facebook", "email": "user123@gmail.com", "domain": "gmail.com",
    "price": 12, "status": "completed",
    "otp": [ { "code": "529170" } ],
    "codeDeadlineAt": 1760001800, "createdAt": 1760000400
  }
}
```

`status`: `waiting_code` | `completed` (at least one code) | `cancelled` (refunded).

### POST /v1/orders/{id}/cancel

Only before the first code. Response: `{"success": true, "data": {"orderId": "...", "status": "cancelled", "refunded": 12}}`.

### POST /v1/orders/{id}/next-code

Asks for another code on the same inbox. Response: `{"success": true, "data": {"orderId": "...", "status": "waiting_code"}}`. Then keep polling `GET /v1/orders/{id}`.

### GET /v1/orders

Latest 100 orders of your key: `orderId`, `service`, `email`, `price`, `createdAt`, `status`.

## Error codes

| HTTP | code | retryable | meaning |
|---|---|---|---|
| 401 | `UNAUTHORIZED` | no | missing or invalid API key |
| 400 | `VALIDATION_ERROR` | no | bad body, quantity outside 1-50, or Idempotency-Key missing |
| 404 | `SERVICE_NOT_FOUND` | no | unknown service/domain |
| 404 | `ORDER_NOT_FOUND` | no | order does not belong to your key |
| 402 | `INSUFFICIENT_BALANCE` | no | top up your balance |
| 409 | `OUT_OF_STOCK` | yes | wait `retryAfterSec`, retry with a NEW Idempotency-Key |
| 409 | `CANNOT_CANCEL` | no | a code already arrived |
| 409 | `NEXT_CODE_UNAVAILABLE` | no | another code cannot be requested right now |
| 503 | `SERVICE_UNAVAILABLE` | yes | temporary, retry shortly |
| 500 | `INTERNAL_ERROR` | yes | retry shortly |

## Notes for AI agents

- Never log or expose the API key. Generate a fresh UUID per new order; reuse it only for retries of the same order.
- Poll every 3-5 seconds, not faster. Many orders: poll each open order in turn.
- Treat `partial` as normal. Request the missing amount again after `retryAfterSec`.
