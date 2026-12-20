# Saathi: a daily call for elders who live alone

Built for **WeMakeDevs Winter Hacks** (AWS), December 2026.

[Watch the demo](https://youtu.be/i0bcHDJ9uzw) ? [Submission write-up](docs/WRITEUP.md) ? [Demo walkthrough](docs/demo-script.md) ? [Sample prescription](samples/prescription.png)

Kamala lives alone. Her daughter Asha lives in another city. On a cold morning, a reminder can tell Kamala that her tablets are due. How does Asha know if her mother felt dizzy and skipped them?

Saathi asks in Hindi or Indian English, listens to the answer and puts the reply on a family dashboard. If transcription is unavailable, the family gets an alert to play the recording and call back. The call runs on a browser phone page. A family member reviews the prescription before any medicines are spoken. The demo uses fictional data.

## Try the public demo

Open the deployed site's **Try the interactive demo** button or go directly to `/demo`. Answer as Kamala and choose a sample reply, or miss two calls to see the retry and family alert. Start over to try another outcome.

The browser simulates these choices with fictional data, a prerecorded Amazon Polly greeting and an ElevenLabs reply. The demo makes no private API requests, records nothing and sends no notifications. The live family dashboard and phone remain separate at `/family` and `/phone` and require the deployment access code when configured.

## How it works

```
Family dashboard                                   Elder's phone page
  |  photo of prescription                            ^  rings, speaks, records reply
  v                                                   |
Amazon S3 --> OCR or vision --> Amazon Bedrock      |
                (reads text)      (medicine schedule) |
                                                      |
EventBridge Scheduler (daily) / "Call now"            |
  --> AWS Step Functions check-in ------------------- +
        1. Greeting with today's medicines, spoken by Amazon Polly (Hindi, voice Kajal)
        2. Ring and wait for the reply (task token), call again once if unanswered
        3. Amazon Transcribe turns the recorded reply into text (hi-IN / en-IN)
        4. Amazon Bedrock judges it: ok / concern / urgent, and whether the medicine was taken
        5. The dashboard shows the alert and SNS publishes to any confirmed subscribers
  Amazon DynamoDB stores elders, schedules, calls and alerts. AWS Lambda runs every step and the web pages.
```

| AWS service | What it does in Saathi |
|---|---|
| Amazon Textract | Primary prescription text reader when available |
| Amazon Bedrock (Nova Lite by default) | Reads images when Textract requires a subscription, drafts schedules and assesses replies |
| Amazon Polly | Speaks the call in Hindi or Indian English |
| Amazon Transcribe | Turns the elder's recorded reply into text |
| AWS Step Functions | Runs each call: ring, wait, retry, understand, escalate |
| Amazon SNS | Emails the family |
| Amazon DynamoDB, Amazon S3 | Data and media |
| AWS Lambda, API Gateway, EventBridge Scheduler | API, web pages, daily trigger |
| AWS SAM | Infrastructure as code (`template.yaml`) |

Keyword rules can raise the alert level or take over if model parsing fails. Speech recognition, image extraction and classification can all make mistakes. Use fictional data only. This prototype cannot diagnose illness or summon emergency help.

## Run it locally (no AWS account needed)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r local/requirements.txt
python local/server.py
```

Open <http://localhost:8000/family> and <http://localhost:8000/phone> side by side (Chrome works best).

1. Add the person Saathi should call.
2. Click **Use the sample prescription**. Check the schedule and save it.
3. On the phone tab, tap **Switch on**. On the dashboard, click **Call now**.
4. Answer on the phone, listen, and reply after the beep (or tap **Type instead**).
   Try "मैं ठीक हूँ, दवा ले ली" (fine) and "चक्कर आ रहा है" (unwell), or don't answer at all.

Local mode runs the same check-in steps in-process: the browser speaks instead of Polly, the browser's speech
recognition (or typing) stands in for Transcribe, and keyword rules stand in for Bedrock and Textract
(the sample prescription's text is built in).

Tests: `cd backend && python -m pytest -q`

## Deploy to AWS

Needs an AWS account, the AWS CLI with credentials, and the [SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html).

1. In the Bedrock console (us-east-1), make sure the model in `BedrockModelId` is available to your account.
2. Deploy:
   ```bash
   sam build
   sam deploy --guided
   ```
3. Set a strong random `ApiToken` when prompted. Keep secrets out of tracked config files. Leave `FamilyEmail` empty for a dashboard-only demo or confirm the SNS subscription if you supply an address. Open the `AppUrl` output (`/family` and `/phone`).

**No installs: AWS CloudShell.** CloudShell (the terminal icon in the AWS console, region us-east-1) already has
the SAM CLI. Download this repo as a ZIP from GitHub, upload it with CloudShell's Actions > Upload file, then:
```bash
unzip saathi-checkin-main.zip && cd saathi-checkin-main
sam build && sam deploy --guided
```

Or deploy from GitHub: add repository secrets `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`
(optional `FAMILY_EMAIL`, `API_TOKEN`), then run the **deploy** workflow from the Actions tab. It deploys the stack,
prints the live link and runs `scripts/smoke_test.py`, which exercises the prescription, call and family alert paths (it adds a test elder called "Smoke Test Devi").

Parameters: `BedrockModelId`, `FamilyEmail`, `ApiToken` (optional access code for the pages),
`RingTimeoutSeconds` (default 90) and `DailyCheckinCron` (India time, default 9:30 AM).

Every saved profile is scheduled for a daily check-in at 09:30 IST by default. AWS usage can incur charges. Media expires after 30 days. For teardown, empty the stack?s media bucket before running `sam delete`. Review retained logs and SAM artifacts separately.

## Project layout

```
template.yaml                 AWS SAM: every AWS resource
statemachine/checkin.asl.json Step Functions definition of one call
backend/saathi/               Python package used by Lambda and by the local server
  prescription.py             Textract + Bedrock prescription reading, rule-based fallback
  voice.py                    Greeting text, Polly, Transcribe
  assess.py                   Bedrock judgement of the reply, keyword safety net
  steps.py, orchestrator.py   The call steps and how they're run
  api.py                      HTTP API (served by Lambda or FastAPI)
  handlers/                   Lambda entry points
backend/web/                  Family dashboard and phone page (plain HTML/JS)
local/server.py               Local server
samples/prescription.png      Sample prescription (made up, for the demo)
```

## Limits and next steps

- The call runs through a web "phone" page; a real phone number would use Amazon Connect.
- Amazon Polly has no Malayalam or Tamil voice yet, so calls are in Hindi or Indian English.
  Transcribe can already hear Malayalam, so pre-recorded family voice prompts could cover it.
- One family per deployment; the optional `ApiToken` is a shared access code, not user accounts.
- Saathi does not give medical advice. It only reminds, listens and tells the family.
