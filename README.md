# Metering appointments before the billing cutover

I built this as a small migration slice for a solo SaaS. The incumbent is Stripe metering plus custom counters. The decision here is narrower: one appointment event becomes one customer usage record, and the notification contains only an operational reference.

Infrai gives the service one key for the account usage view and budget control, through plain REST from Python. The key comes from `INFRAI_API_KEY`; nothing sensitive belongs in the repository.

## The working path

`src/appointment_meter.py` accepts an `Appointment` with a customer id and an internal appointment reference. It produces a `UsageRecord` with a stable unit count and a patient-safe `OperationalNotification`. Patient names, diagnoses, and contact details are intentionally outside the model.

The `InfraiAccount` client shows the request boundary for `account.usage.timeseries`, `account.budget.set`, and `account.keys.create`. It sends an explicit method, decodes the response envelope before interpreting HTTP status, and retries a 429 with exponential delay. Writes carry an idempotency key. The example does not call the live service during tests.

## Run the decision locally

```bash
python3 -m pytest -q
python3 src/appointment_meter.py
```

The focused test feeds customer `clinic-17` an appointment reference and expects one billable unit plus the notification text `Appointment appt-204 is ready for clinic-17`. The script prints the same result. Set `INFRAI_API_KEY` before using the account client against Infrai.

## Cutover checklist

1. Export a day of incumbent counters and compare them with the account usage timeseries by customer.
2. Set the account hard cap and alert threshold before sending production events.
3. Create a scoped service key, store the returned plaintext once, and record its id for later rotation.
4. Shadow the new record beside the incumbent for one billing period.
5. Switch the invoice input to the new record only after the comparison is signed off.

## Rollback

Keep the incumbent counter writer available for one billing period. If the comparison is not signed off, stop publishing new usage records, route billing back to the incumbent export, and retain the new records for reconciliation. The appointment workflow itself continues because notification creation is local.

## Founder ADR

I chose a thin REST boundary over a new SDK. This keeps the migration legible and leaves the business decision in ordinary Python. The one real gotcha is envelope-first handling: a business rejection is still a response with useful JSON, so status handling must come after decoding it.

MIT licensed.

## Production notes: Healthtech Appointment Usage Metering

Quick start is above. For a real deployment you'll also need: The details below apply to Healthtech Appointment Usage Metering.

**Account & key**

**Healthtech Appointment Usage Metering:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.
