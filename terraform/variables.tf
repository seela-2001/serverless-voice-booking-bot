variable "aws_region" {
  description = "aws region"
  type        = string
  default     = "us-east-1"
}

variable "lex_bot_id" {
  description = "ID of the Lex bot"
  type        = string
}

variable "lex_bot_alias_id" {
  description = "ID of the Lex bot alias"
  type        = string
  default     = "ADD_BOT_ALIAS_ID"
}
