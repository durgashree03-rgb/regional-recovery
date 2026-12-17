terraform {
  required_version = ">= 1.7"
}

variable "snapshot" {
  type = object({
    source      = string
    destination = string
    encrypted   = bool
    age_minutes = number
    state       = string
  })
}

# A provider-free gate, so the tests never provision cloud resources.
resource "terraform_data" "recovery_plan" {
  input = var.snapshot
  lifecycle {
    precondition {
      condition     = var.snapshot.source == "us-east-1" && var.snapshot.destination == "us-west-2"
      error_message = "Check source and standby regions."
    }
    precondition {
      condition     = var.snapshot.encrypted && var.snapshot.state == "completed"
      error_message = "Require a completed encrypted copy."
    }
    precondition {
      condition     = var.snapshot.age_minutes >= 0 && var.snapshot.age_minutes <= 60
      error_message = "Backup falls outside the recovery point target."
    }
  }
}
