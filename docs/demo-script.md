# Demo video script (target 2:45)

Record the screen with the family dashboard on the left and the phone page on the right.
Set the call language to Hindi. Have your email inbox open in another tab.

| Time | Show | Say |
|---|---|---|
| 0:00-0:20 | A cold-morning photo or the landing page | "Every winter, cold waves hit old people who live alone hardest. Their children live in other cities and only find out something's wrong much later. This is Saathi." |
| 0:20-0:50 | Dashboard: add Kamala ji, click "Use the sample prescription", schedule appears | "The family photographs the prescription once. Amazon Textract reads it and Amazon Bedrock turns it into a schedule: Amlodipine every morning after food, Metformin morning and night. The family checks it and saves." |
| 0:50-1:30 | Click Call now. Phone rings, Answer, Polly speaks in Hindi | "Every morning at 9:30, Saathi calls. Amazon Polly speaks in Hindi and names exactly which tablets are due right now." Reply: "मैं ठीक हूँ, दवा ले ली". Dashboard turns to All well. |
| 1:30-2:05 | Call again. Reply "मुझे चक्कर आ रहा है, दवा नहीं ली" | "If something's wrong, Amazon Transcribe hears it, Bedrock understands she's dizzy and skipped her tablet, and the family gets an email straight away." Show the email arriving. |
| 2:05-2:25 | Call again and don't answer | "If nobody picks up, Saathi calls once more, then alerts the family." Show the no-answer alert. |
| 2:25-2:45 | AWS Step Functions console: the execution graph; then the services table from the README | "Each call is one Step Functions execution: it waits for the reply, retries, and escalates only when it should. Textract, Bedrock, Polly, Transcribe, Step Functions, SNS, all deployed with AWS SAM. Saathi: so nobody living alone goes unnoticed this winter." |

Tips: keep the ring timeout short for recording (deploy with `RingTimeoutSeconds=30`) so the no-answer part
doesn't take minutes. Record each part separately and join them; the judges watch for under 3 minutes.
