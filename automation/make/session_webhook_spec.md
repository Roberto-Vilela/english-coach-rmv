# Session Webhook Spec

## URL
https://hook.make.com/your-webhook-url

## Trigger
When a writing session is finalized.

## Payload (JSON)
```json
{
  "user_id": "string",
  "text": "string",
  "corrected_text": "string",
  "improved_text": "string",
  "feedback_points": ["string"],
  "prompt_type": "string",
  "timestamp": "ISO-8601"
}
```
