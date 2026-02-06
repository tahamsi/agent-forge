package agentforge

default allow := false

allow if {
  input.action == "spawn"
  input.request.budget.max_depth <= input.config.security.caps.max_spawn_depth
  input.request.budget.max_children <= input.config.security.caps.max_agents_per_root
  input.request.budget.max_tokens <= input.config.security.caps.max_tokens
  input.request.budget.max_seconds <= input.config.security.caps.max_seconds
  input.request.budget.max_usd <= input.config.security.caps.max_usd
} else if {
  input.action == "deploy"
  input.request.environment == "local"
  input.request.eval_score >= input.config.security.eval_threshold
  not blacklisted
} else if {
  input.action == "deploy"
  input.request.environment == "sandbox"
}

blacklisted if {
  template := input.request.template_id
  template in input.config.security.blacklisted_templates
}
