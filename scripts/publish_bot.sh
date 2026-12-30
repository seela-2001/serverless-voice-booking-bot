#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ -f "$ROOT/.env" ]; then
  set -a
  source "$ROOT/.env"
  set +a
fi

: "${BOT_ID:?BOT_ID is missing}"
: "${BOT_ALIAS_ID:?BOT_ALIAS_ID is missing}"
export AWS_DEFAULT_REGION="${AWS_REGION:-us-east-1}"
ALIAS_ID="$BOT_ALIAS_ID"
LAMBDA_ARN=$(terraform -chdir="$ROOT/terraform" output -raw lambda_function_arn)


echo "Building draft..."
aws lexv2-models build-bot-locale --bot-id "$BOT_ID" --bot-version DRAFT --locale-id en_US >/dev/null
aws lexv2-models wait bot-locale-built --bot-id "$BOT_ID" --bot-version DRAFT --locale-id en_US

echo "Creating version..."
VERSION=$(aws lexv2-models create-bot-version --bot-id "$BOT_ID" \
  --bot-version-locale-specification '{"en_US":{"sourceBotVersion":"DRAFT"}}' \
  --query botVersion --output text)
aws lexv2-models wait bot-version-available --bot-id "$BOT_ID" --bot-version "$VERSION"

echo "Pointing prod to version $VERSION..."
aws lexv2-models update-bot-alias --bot-id "$BOT_ID" --bot-alias-id "$ALIAS_ID" \
  --bot-alias-name prod --bot-version "$VERSION" \
  --bot-alias-locale-settings "{\"en_US\":{\"enabled\":true,\"codeHookSpecification\":{\"lambdaCodeHook\":{\"lambdaARN\":\"$LAMBDA_ARN\",\"codeHookInterfaceVersion\":\"1.0\"}}}}" >/dev/null

echo "Done."
