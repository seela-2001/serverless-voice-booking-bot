# Serverless Voice Booking Bot

An appointment booking bot built with Amazon Connect, Lex V2, Polly, Lambda (Python), DynamoDB and Terraform. Customers can book, check and cancel appointments in a conversation.

> **Status:** booking works end to end through Amazon Connect chat. Browser voice calls are not yet verified: `StartWebRTCContact` returns `LimitExceededException` on the current AWS account.

## Architecture

![Architecture](docs/architecture.png)

| Component | Role | Region | Managed by |
|---|---|---|---|
| Amazon Connect | Contact flow and chat/voice channel | us-west-2 | Console |
| Amazon Lex V2 | Intents and slots | us-east-1 | Console + publish script |
| Amazon Polly (Joanna) | Speech for voice contacts | via Connect | Console |
| AWS Lambda (Python 3.11) | Validation and booking logic | us-east-1 | Terraform |
| Amazon DynamoDB | Appointments | us-east-1 | Terraform |
| IAM, CloudWatch Logs | Permissions and logs | us-east-1 | Terraform |
| Amazon S3 | Terraform remote state | us-east-1 | Terraform |

## Features

- Book, check and cancel appointments
- Rejects unavailable or invalid times before asking for confirmation
- Half-hour slots from 9 AM to 5 PM (Africa/Cairo), up to 60 days ahead
- Prevents double booking with a DynamoDB conditional write
- Re-asks only for the value that was wrong

## Booking flow

![Booking sequence](docs/booking-sequence.png)

## Contact flow

![Contact flow](docs/booking-flow.png)

## Data model

Table `Appointments` (provisioned capacity)

| Key | Partition key | Sort key |
|---|---|---|
| Table | `date` (`YYYY-MM-DD`) | `time` (`HH:MM`) |
| GSI `AppointmentsSecondIndex` | `phone` | `date` |

Items also store the customer's `name`.

## Project structure

```
.
├── docs/                 # Diagrams
├── lambda/index.py       # Bot logic
├── scripts/              # publish_bot.sh
├── terraform/
│   ├── provider.tf
│   ├── backend.tf        # S3 remote state
│   ├── variables.tf
│   ├── dynamodb.tf
│   ├── iam.tf
│   ├── lambda.tf         # Function and Lex invoke permission
│   ├── cloudwatch.tf     # Log group
│   ├── outputs.tf
│   └── terraform.tfvars.example
├── tests/test_index.py   # Unit tests
├── web/                  # Test page for the Connect widget
└── .github/workflows/ci.yml
```

## Setup

### Prerequisites

- AWS account and configured AWS CLI
- Terraform 1.11 or later
- Python 3.11

### 1. State bucket (first run only)

The Terraform in `terraform/` also manages the S3 bucket that stores its own state, so the bucket has to exist before the S3 backend can be used.

1. Choose your own bucket name and use it in both the bucket resource and the `backend "s3"` block.
2. Comment out the `backend "s3"` block.
3. Create `terraform.tfvars` and apply with local state:

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # set your bot and alias IDs
terraform init
terraform apply
```

4. Uncomment the block and move the state to S3:

```bash
terraform init -migrate-state
```

### 2. Infrastructure

After the first run, deploy changes with:

```bash
cd terraform
terraform apply
```

If the bot does not exist yet, use a placeholder bot ID and apply again after step 3.

### 3. Lex bot (us-east-1)

Create an `English (US)` bot with these intents:

| Intent | Slots |
|---|---|
| `BookAppointment` | `Name`, `Phone`, `Date`, `Time` |
| `CheckAppointment` | `Phone` |
| `CancelAppointment` | `Phone`, `Date` |
| `Greeting`, `GoodBye` | none |

- Enable the Lambda fulfillment code hook for book, check and cancel.
- For `BookAppointment`, also enable initialization and validation, and invoke the dialog code hook after the `Time` slot.
- Create a version and a `prod` alias, and attach the Lambda to the alias.

### 4. Amazon Connect

Create an instance, add the bot's `prod` alias, and build the contact flow shown above.

## Publishing bot changes

```bash
cp .env.example .env     # set BOT_ID, BOT_ALIAS_ID, AWS_REGION
./scripts/publish_bot.sh
```

This builds the draft, creates a version and points `prod` to it. Lambda code changes only need `terraform apply`.

## Testing and CI

```bash
pip install pytest boto3
pytest -q
```

GitHub Actions runs the tests, `terraform fmt -check` and `terraform validate` when Terraform or Lambda code changes. Deployment is manual.

## Web calling (experimental)

Create a communications widget in Connect with `http://localhost:3000` as an allowed domain. Paste its snippet, without the `<script>` tags, into `web/widget.js` (ignored by Git).

```bash
cd web
python3 -m http.server 3000 --bind 127.0.0.1
```

## Security and limitations

- The Lambda role is limited to the actions and resources it uses.
- Callers are identified only by the phone number they give, with no verification. Anyone who knows a number can view or cancel its appointments. Do not use this with real customer data.
- English only.

## Cleanup

1. Delete the communications widget and the Connect instance (us-west-2).
2. Delete the Lex bot (us-east-1).
3. Move the state back to local: comment out the `backend "s3"` block in `terraform/`, then run `terraform init -migrate-state`.
4. Empty the state bucket, including all object versions (S3 console, **Empty**).
5. Remove `prevent_destroy` if it is set, then run `terraform destroy` in `terraform/`.
