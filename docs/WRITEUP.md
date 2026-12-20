# Saathi: a daily call for elders who live alone

## The problem this winter
Cold waves are hardest on old people who live alone. Their children often live in another city. When a parent
skips a blood-pressure tablet, feels dizzy, or simply doesn't pick up the phone on a freezing morning, nobody finds
out until much later. Daily phone calls from family are hard to keep up, and apps built for young people don't fit
someone who has only ever used a basic phone.

## What Saathi does
- **Reads the prescription.** The family photographs the doctor's prescription once. Saathi turns it into a medicine
  schedule (morning, afternoon, night, before or after food, weekly doses) that the family checks and saves.
- **Calls every morning in Hindi.** The phone rings with a warm greeting, asks how they feel in the cold, and names
  the tablets due right now from their own prescription.
- **Listens.** The elder just talks. Saathi understands whether they're fine, unwell, or need help now, and whether
  they took their medicine.
- **Tells the family at once** by email when something is wrong: no answer after two tries, feeling unwell,
  missed medicine, or urgent words like chest pain or a fall. The family dashboard shows every call, what was said,
  and every alert.

## Who it's for
Elderly people living alone through the cold wave, and the sons and daughters who worry about them from far away.
The elder needs nothing but a phone that rings and a voice to answer.

## Where AWS fits
| Step | AWS service |
|---|---|
| Read the prescription photo | Amazon Textract |
| Turn it into a schedule; understand the reply | Amazon Bedrock |
| Speak the call in Hindi | Amazon Polly (neural voice Kajal) |
| Hear the reply | Amazon Transcribe (hi-IN) |
| Run each call: ring, wait, call again, understand, escalate | AWS Step Functions (task tokens, retries, timeouts) |
| Email the family | Amazon SNS |
| Daily trigger at 9:30 AM India time | Amazon EventBridge Scheduler |
| Data and media | Amazon DynamoDB, Amazon S3 |
| API and web pages | AWS Lambda, Amazon API Gateway |
| Infrastructure as code | AWS SAM |

Step Functions is the heart of it: each check-in is one execution that waits for the elder's reply with a task
token, times out and calls again if nobody answers, and only alerts the family when it should.

## Built to be trusted
- A safety net of Hindi and English keywords checks every reply alongside Bedrock. It can only raise the alert
  level, never lower it, so a clear "seene mein dard" is never missed because of a model slip.
- The family always confirms the schedule Saathi read before any call uses it.
- Saathi gives no medical advice. It reminds, listens and tells the family.

## Try it
- Live app: ADD LINK AFTER DEPLOY (`/family` for the dashboard, `/phone` for the elder's phone)
- Code: https://github.com/Ep1cGaimer/saathi-checkin
- Runs locally with no AWS account in demo mode (`python local/server.py`).

## What's next
- A real phone number through Amazon Connect, so the elder can use any basic phone.
- Malayalam, Tamil and other languages as Polly voices arrive (Transcribe already hears Malayalam).
- Weekly summaries for the family and a refill reminder when a course is about to end.
