data "aws_caller_identity" "current" {}

data "archive_file" "booking_bot" {
  type        = "zip"
  source_file = "${path.module}/../lambda/index.py"
  output_path = "${path.module}/lambda.zip"
}


resource "aws_lambda_function" "lambda_function" {
  filename         = data.archive_file.booking_bot.output_path
  source_code_hash = data.archive_file.booking_bot.output_base64sha256
  function_name    = "booking-bot"
  role             = aws_iam_role.lambda_role.arn
  handler          = "index.lambda_handler"

  runtime = "python3.11"

  environment {
    variables = {
      TABLE_NAME  = aws_dynamodb_table.appointment_table.name
      ENVIRONMENT = "dev"
      LOG_LEVEL   = "info"
    }
  }

  tags = {
    Environment = "dev"
    Application = "booking-bot"
  }
}

resource "aws_lambda_permission" "allow_lex" {
  statement_id  = "AllowLexInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.lambda_function.function_name
  principal     = "lexv2.amazonaws.com"
  source_arn    = "arn:aws:lex:us-east-1:${data.aws_caller_identity.current.account_id}:bot-alias/${var.lex_bot_id}/${var.lex_bot_alias_id}"
}
