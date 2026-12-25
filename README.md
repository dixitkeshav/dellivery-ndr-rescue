# Dellivery Rescue
A multilingual delivery recovery pilot with a simulated customer chat, a live desk and a sandbox TMS adapter. Python 3.13, Waitress and encrypted SQLite or PostgreSQL. Install pinned dependencies with `python3 -m pip install -r requirements.txt`.

[Open the live simulation](https://dellivery-rescue-ops-jajj.onrender.com/) with token `demo`. Each browser session has separate fictional orders. Use fictional details only. The same URL accepts the evaluator API. See [test evidence and availability limits](docs/VERIFICATION.md).

## Local demo
Run from this directory.

    OPS_TOKEN=demo PUBLIC_DEMO=1 python3 server.py

Open http://127.0.0.1:8040 and choose Conversations, then Customer chat. The demo signs in automatically. Use the workspace menu to switch accounts. Send “tomorrow morning”, then “yes”. Select an eligible date if tomorrow is Sunday. Inspect the timeline. Try takeover on another open shipment. The customer link grants access to that chat. Demo writes are simulated. Use a new DB path to reset the demo.

## Frontend
The [Figma workspace](https://www.figma.com/design/V2Z3I2OmENdxzYGjiShNsA?node-id=2-2) contains editable reference frames. Run `python3 ui/build.py` after changing the modules in ui/. Commit the generated index.html. Restart the server to load the new build. The app uses hash links because the backend serves HTML at the root. Existing customer links still work.

- Five interactive demo orders run through the existing server. A separate 45-row fictional history provides read-only examples. Hide it in Settings for metrics based only on the five interactive orders.
- Guided demo shows five step-through simulations. Brand preferences are local previews. No merchant policy changes are sent. Shipment fields absent from the API are shown as unavailable.
- For tests, start an isolated demo with `DB=:memory: PUBLIC_DEMO=1 OPS_TOKEN=demo python3 server.py`. Run `python3 browser_test.py` and `python3 ui_check.py` with Chrome and Playwright available. Both use fresh browser sessions. Set DEMO_URL to test another demo deployment.
- The redesign used UI UX Pro Max and [Unslop by Damir Sokolovsky](https://heydamir.design/unslop) for design review, plus Figma for editable layouts. Lucide SVG licensing is included in ui/LICENSE-lucide.

## Sandbox
Export environment variables from .env.example in the shell. Use a strong private OPS_TOKEN. Set TMS_KEY for a dedicated desk tenant. The worker reads open pages and records local openers. Set ENABLE_EVAL=1 to enable the two evaluation POST routes without a login. The evaluator provides its own Bearer key as tms_api_key and AWB to /api/eval/conversations, then text to /api/eval/conversations/{conversation_id}/messages. Keep evaluator tenants separate from desk tenants.

    python3 -m unittest -v
    python3 replay.py /path/to/sample_conversations.jsonl

With a fresh local demo running, ui_check.py uses an existing Playwright and Chrome installation. live.py mutates five consecutive disposable sandbox shipments. Run a separate server with ENABLE_EVAL=1 PORT=8041 and pass a private key file path, starting suffix number and AWB prefix to live.py. Use fresh suffixes and a day when tomorrow is valid.

## Evidence and boundaries
25 offline tests passed. Chrome checked 390px customer chat and desk control. Replay matched 300/300 final outcome checks with a fixed Tuesday, mocked serviceability and simulated execution. This measures rules on known templates, excludes production accuracy, and does not score every intermediate response. Sandbox tests verified all five writes and repeated confirmations. See docs/BUILD_CHECKLIST.md.
Desk metrics use recorded openers, verified resolutions including returns, verified retries and address changes divided by contacted, and median elapsed minutes. Pending payments are excluded from rescued. No actual payment or final delivery tracking.
The public instance runs on free Render hosting with a sleeping web process and expiring database. Keep DATA_KEY private. Local runs generate a companion key file. Configure BRAND_TOKENS as a JSON object mapping brand to operator token. BRAND_RULES maps a brand to optional greeting, languages and actions arrays, for example `{"Plum":{"greeting":"Hello from Plum","languages":["en","hi"],"actions":["address","reattempt"]}}`. STOP always takes precedence. For normalized callbacks, POST a JSON object containing awb to /webhook with X-Webhook-Token matching WEBHOOK_TOKEN. Live desk sync requires TMS_KEY. Public demo mode does not expose a live merchant desk.
The parser supports common language templates and explicit city labels. Unsupported requests need a person. See [architecture](ARCHITECTURE.md) for limits. No real voice, WhatsApp dispatch, model inference or billing.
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
Codex inspected pilot fixtures, authored code, tests and documentation, and used Figma to lay out the queue. Runtime language processing is local pattern matching. No customer data is sent to an AI model by the application.
