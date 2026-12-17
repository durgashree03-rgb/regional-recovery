variables {
  snapshot = {
    source      = "us-east-1"
    destination = "us-west-2"
    encrypted   = true
    age_minutes = 60
    state       = "completed"
  }
}
run "accept_boundary" {
  command = plan
}
run "reject_stale" {
  command = plan
  variables {
    snapshot = {
      source      = "us-east-1"
      destination = "us-west-2"
      encrypted   = true
      age_minutes = 61
      state       = "completed"
    }
  }
  expect_failures = [terraform_data.recovery_plan]
}
run "reject_unencrypted" {
  command = plan
  variables {
    snapshot = {
      source      = "us-east-1"
      destination = "us-west-2"
      encrypted   = false
      age_minutes = 5
      state       = "completed"
    }
  }
  expect_failures = [terraform_data.recovery_plan]
}
