resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/booking-bot"
  retention_in_days = 7
}
