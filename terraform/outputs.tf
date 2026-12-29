output "dynamodb_table_name" {
  description = "Name of the appointments table"
  value       = aws_dynamodb_table.appointment_table.name
}

output "dynamodb_table_arn" {
  description = "ARN of the appointments table"
  value       = aws_dynamodb_table.appointment_table.arn
}

output "lambda_function_name" {
  description = "Name of the booking Lambda"
  value       = aws_lambda_function.lambda_function.function_name
}

output "lambda_function_arn" {
  description = "ARN of the booking Lambda"
  value       = aws_lambda_function.lambda_function.arn
}

output "lambda_log_group_name" {
  description = "CloudWatch log group of the Lambda"
  value       = aws_cloudwatch_log_group.lambda.name
}
