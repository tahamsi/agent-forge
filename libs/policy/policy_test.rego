package agentforge

import data.agentforge

caps := {
  "max_spawn_depth": 2,
  "max_agents_per_root": 10,
  "max_tokens": 1000,
  "max_seconds": 60,
  "max_usd": 5.0
}

config := {
  "security": {
    "caps": caps,
    "eval_threshold": 0.7,
    "blacklisted_templates": ["bad"]
  }
}

test_spawn_allowed if {
  req := {
    "action": "spawn",
    "config": config,
    "request": {
      "budget": {
        "max_depth": 1,
        "max_children": 2,
        "max_tokens": 100,
        "max_seconds": 10,
        "max_usd": 1.0
      }
    }
  }
  agentforge.allow with input as req
}

test_deploy_denied_blacklisted if {
  req := {
    "action": "deploy",
    "config": config,
    "request": {
      "environment": "local",
      "eval_score": 0.9,
      "template_id": "bad"
    }
  }
  not agentforge.allow with input as req
}
