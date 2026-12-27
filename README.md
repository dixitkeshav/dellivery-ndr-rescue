# Dellivery Rescue
A multilingual delivery recovery pilot with a simulated customer chat, a live desk and a sandbox TMS adapter. Python 3.13, Waitress and encrypted SQLite or PostgreSQL. Install pinned dependencies with `python3 -m pip install -r requirements.txt`.

[Open the live simulation](https://dellivery-rescue-ops-jajj.onrender.com/) with token `demo`. Each browser session has separate fictional orders. Use fictional details only. The same URL accepts the evaluator API. See [test evidence and availability limits](docs/VERIFICATION.md).

## Project leadership

**Keshav Dixit** planned the project and designed the end-to-end architecture. He set the priorities for customer recovery, TMS verification and operator takeover, and chose the hosting and data privacy constraints. [AI usage](#ai-usage) describes how Codex supported the build.

## Local demo
Run from this directory.

    OPS_TOKEN=demo PUBLIC_DEMO=1 python3 server.py

Open http://127.0.0.1:8040 and choose Conversations, then Customer chat. The demo signs in automatically. Use the workspace menu to switch accounts. Send “tomorrow morning”, then “yes”. Select an eligible date if tomorrow is Sunday. Inspect the timeline. Try takeover on another open shipment. The customer link grants access to that chat. Demo writes are simulated. Use a new DB path to reset the demo.

## Frontend
The [Figma workspace](https://www.figma.com/design/V2Z3I2OmENdxzYGjiShNsA?node-id=2-2) contains editable reference frames. Run `python3 ui/build.py` after changing the modules in ui/. Commit the generated index.html. Restart the server to load the new build. The app uses hash links because the backend serves HTML at the root. Existing customer links still work.

- Five interactive demo orders run through the existing server. A separate 45-row fictional history provides read-only examples. It is off by default. Use Show examples to opt in. The [sandbox feed](https://dellivery-rescue-ops-jajj.onrender.com/#/evidence) shows redacted records from a separate TMS tenant. Paste your own evaluation conversation ID there to see its action history without message text. Treat that ID as a private capability.
- Guided demo shows five step-through simulations. The server saves brand policies separately for each demo visitor. Authorized desk administrators can change allowed actions, opening language defaults and greeting style. Desk hours are informational. Shipment fields absent from the API are shown as unavailable.
- For tests, start an isolated demo with `DB=:memory: PUBLIC_DEMO=1 OPS_TOKEN=demo python3 server.py`. Run `python3 browser_test.py` and `python3 ui_check.py` with Chrome and Playwright available. Both use fresh browser sessions. Set DEMO_URL to test another demo deployment.
- The redesign used UI UX Pro Max and [Unslop by Damir Sokolovsky](https://heydamir.design/unslop) for design review, plus Figma for editable layouts. Lucide SVG licensing is included in ui/LICENSE-lucide.

## Sandbox
Export environment variables from .env.example in the shell. Use a strong private OPS_TOKEN. Set TMS_KEY for a dedicated desk tenant. The worker reads open pages and records local openers. Set ENABLE_EVAL=1 to enable the two evaluation POST routes without a login. The evaluator provides its own Bearer key as tms_api_key and AWB to /api/eval/conversations, then text to /api/eval/conversations/{conversation_id}/messages. Keep evaluator tenants separate from desk tenants.

    python3 -m unittest -v
    python3 replay.py /path/to/sample_conversations.jsonl

With a fresh local demo running, ui_check.py uses an existing Playwright and Chrome installation. live.py mutates five consecutive disposable sandbox shipments. Run a separate server with ENABLE_EVAL=1 PORT=8041 and pass a private key file path, starting suffix number and AWB prefix to live.py. Use fresh suffixes. The test sends a separately confirmed slot after the address correction.

## Evidence and boundaries
67 automated tests passed. The [replay and incident report](docs/VERIFICATION.md) covers 300 known pilot conversations, including all four address fields. The local TMS simulator checks the actual proposals and readback path. The sandbox recovered after the December 26 HTTP 500 incident. All five operations passed live readback on December 27 IST. The app leaves unverified actions pending.

The dashboard counts only reattempts in the rescue numerator. An address edit alone is still open, and a prepaid request is not proof of payment. Confirmed bookings are a proxy until the courier supplies final delivery data. See [free database migration safeguards](docs/MIGRATION.md).

The public instance runs on free Render hosting. After the January 22 database expiry, the demo and evaluator can start with temporary storage. These sessions reset on restart. See [continuity details](docs/MIGRATION.md). Keep DATA_KEY private. Local runs generate a companion key file. Configure BRAND_TOKENS as a JSON object mapping brand to operator token. BRAND_RULES maps a brand to optional greeting, languages and actions arrays, for example `{"Plum":{"greeting":"Hello from Plum","languages":["en","hi"],"actions":["address","reattempt"]}}`. STOP always takes precedence. For normalized callbacks, POST a JSON object containing awb to /webhook with X-Webhook-Token matching WEBHOOK_TOKEN. Use TMS_KEY for a private desk. The published read-only feed requires SANDBOX_FEED=1 with a separate sandbox credential SANDBOX_FEED_KEY. The public feed is disabled for private TMS_KEY deployments. Never put production credentials in the sandbox setting.
The parser supports common language templates and explicit city labels. Unsupported requests need a person. See [architecture](ARCHITECTURE.md) for limits. No external generative model, WhatsApp dispatch or billing.
## Exotel trial
Voice is disabled by default. The server can request one Exotel flow for a specific private desk case after the unanswered reminder. Demo, sandbox feed and evaluator sessions are excluded. One authorized free-trial call returned keypad choice 1 to an isolated test case. The morning proposal awaits confirmation. Choice 2 requests a person and 9 stops contact. The public service has no active dialing grant. See [verification](docs/VERIFICATION.md).

## Evaluator example
Set ENABLE_EVAL=1 when self-hosting. Use a fresh sandbox AWB.

```
POST /api/eval/conversations
{"awb":"<sandbox AWB>","tms_api_key":"<private sandbox key>"}
→ {"conversation_id":"<id>","messages":[{"text":"..."}]}

POST /api/eval/conversations/<id>/messages
{"text":"Tomorrow morning"}
→ {"messages":[{"text":"..."}]}
```

Send the explicit confirmation to the same message URL. STOP returns an empty messages array.
## AI usage
**Development.** Under Keshav’s direction, Codex inspected the pilot data, implemented the application, used Figma for the operator queue, wrote documentation, ran automated and live sandbox tests, and assisted with deployment.

**Runtime.** A local character-trigram nearest-example classifier routes unfamiliar greetings, address, human-support and received-parcel wording. It skips numbers, email-like strings and long messages. Rules control all writes. No prompts, transcripts or credentials are sent to external model providers.

## Customer calendar
After a verified reattempt, customer chat offers a private calendar file for the retry date. The chosen slot appears in the title in India time. No exact arrival time is promised. Demo entries are marked as simulated. The download stays on the device.
