# A weekday logistics digest with delivery proof and exceptions

I run this shape of service as a solo SaaS founder: decide what needs attention, then make the scheduled handoff boring. Infrai keeps the schedule and the mail send behind a single `INFRAI_API_KEY`; the worker uses the same base URL and credential that registered the job.

Start with working code. `digest_worker.py` is both the tiny HTTP receiver and the schedule command. It accepts shipment events, proof documents, and exceptions, then sends one concrete subscriber digest. No middle relay copies data between a scheduler account and a mail account.

## The one decision that matters

An exception stops being open once its shipment has a `delivered` event. The digest still records its proof document, while only unresolved exceptions reach the attention list. That is the business rule in `compose_digest()`.

```bash
pip install -r requirements.txt
python3 -m pytest -q
```

Input: one delivered shipment with a late-scan exception, plus one shipment needing address review. Expected result: the subject says `1 open exception(s)`, the late scan is absent from the exception list, and the signed receipt is shown. The command above verifies that exact decision locally.

## Put it on the clock

Set the one key and start the receiver in one terminal:

```bash
export INFRAI_API_KEY=your_key
python3 digest_worker.py
```

Deploy that receiver somewhere reachable, then point the weekday job at its public URL:

```bash
export INFRAI_API_KEY=your_key
export DIGEST_WORKER_URL=https://your-service.example/digest/run
python3 digest_worker.py
```

The second command prints the returned job id. `cron.create` posts to that URL at 07:00 on weekdays; the endpoint calls `email.batch.send` immediately with the shipment payload it received. One key moves through both calls, and `INFRAI_BASE_URL` can be set once when you need a different API host.

## The founder's trade-off

The alternative, inngest/cron plus resend, means two signups and two credential sets. I would also write the boundary that hands the scheduled invocation to the mail provider: its authentication, request translation, and deployment configuration. Here the schedule and the mailer share one credential, so the service has one small request path to own.

The only real gotcha is business, not infrastructure: define what closes an exception before people start reading the digest as an escalation queue. This example treats a delivered event as closure; change `compose_digest()` if your operations team uses another rule.

## Files worth reading

`logistics_digest.py` holds the typed request models and the decision. `infrai_client.py` owns explicit HTTP methods, envelope decoding, rate-limit retry, and idempotent email writes. `digest_worker.py` shows the scheduler-to-mail handoff in one process.

MIT

## Before this ships: Weekday Logistics Digest

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Weekday Logistics Digest.

**Account & key**

**Weekday Logistics Digest:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Weekday Logistics Digest: Email deliverability (required for real sending)**
- **Weekday Logistics Digest:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Weekday Logistics Digest:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Weekday Logistics Digest:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.

**Weekday Logistics Digest: Scheduled / background work**
- **Weekday Logistics Digest:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Weekday Logistics Digest:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.
