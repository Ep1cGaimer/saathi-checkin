# Saathi: a daily call for elders who live alone

Built for **WeMakeDevs Winter Hacks** (AWS), December 2026.

Every winter, cold waves hit elderly people who live alone hardest. A missed blood-pressure tablet or an unanswered
phone often goes unnoticed until it's too late, because the family lives in another city.

Saathi calls them every morning in Hindi. It asks how they feel, reminds them which tablets are due (read straight
from the doctor's prescription), listens to the reply, and tells the family at once if there's no answer or they
sound unwell.

## How it works

```
Family dashboard                                   Elder's phone page
  |  photo of prescription                            ^  rings, speaks, records reply
  v                                                   |
Amazon S3 --> Amazon Textract --> Amazon Bedrock      |
                (reads text)      (medicine schedule) |
                                                      |
EventBridge Scheduler (daily) / "Call now"            |
  --> AWS Step Functions check-in ------------------- +
        1. Greeting with today's medicines, spoken by Amazon Polly (Hindi, voice Kajal)
        2. Ring and wait for the reply (task token), call again once if unanswered
        3. Amazon Transcribe turns the recorded reply into text (hi-IN / en-IN)
        4. Amazon Bedrock judges it: ok / concern / urgent, and whether the medicine was taken
        5. Amazon SNS emails the family when it isn't ok, and the dashboard shows the alert
  Amazon DynamoDB stores elders, schedules, calls and alerts. AWS Lambda runs every step and the web pages.
```

| AWS service | What it does in Saathi |
|---|---|
| Amazon Textract | Reads the prescription photo |
| Amazon Bedrock (Nova Lite by default) | Turns prescription text into a schedule; judges the spoken reply |
| Amazon Polly | Speaks the call in Hindi or Indian English |
| Amazon Transcribe | Turns the elder's recorded reply into text |
| AWS Step Functions | Runs each call: ring, wait, retry, understand, escalate |
| Amazon SNS | Emails the family |
| Amazon DynamoDB, Amazon S3 | Data and media |
| AWS Lambda, API Gateway, EventBridge Scheduler | API, web pages, daily trigger |
| AWS SAM | Infrastructure as code (`template.yaml`) |

Safety net: if a Bedrock reply can't be used, keyword rules take over, and the rules can only raise the alert level
the model gives, never lower it, so a clear "chest pain" is never missed.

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
   sam deploy --guided --parameter-overrides FamilyEmail=you@example.com
   ```
3. Confirm the SNS subscription email, then open the `AppUrl` output (`/family` and `/phone`).

**No installs: AWS CloudShell.** CloudShell (the terminal icon in the AWS console, region us-east-1) already has
the SAM CLI. Download this repo as a ZIP from GitHub, upload it with CloudShell's Actions > Upload file, then:
```bash
unzip saathi-checkin-main.zip && cd saathi-checkin-main
sam build && sam deploy --guided --parameter-overrides FamilyEmail=you@example.com RingTimeoutSeconds=45
```

Or deploy from GitHub: add repository secrets `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`
(optional `FAMILY_EMAIL`, `API_TOKEN`), then run the **deploy** workflow from the Actions tab. It deploys the stack,
prints the live link and runs `scripts/smoke_test.py`, which checks Textract, Bedrock, Polly, Transcribe and the
family alert end to end (it adds a test elder called "Smoke Test Devi").

Parameters: `BedrockModelId`, `FamilyEmail`, `ApiToken` (optional access code for the pages),
`RingTimeoutSeconds` (default 90) and `DailyCheckinCron` (India time, default 9:30 AM).

Cost for a demo is small: each call is a few Polly characters, one short Transcribe job and two small Bedrock calls.
Media in S3 expires after 30 days. Run `sam delete` when you're done.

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
