# Agent Safety Policy

**YAML-based allow/ask/block rules engine for coding agents.**

Give your AI coding agents a safety boundary they can't cross. Define what actions are allowed autonomously, which require human approval, and what's always blocked — all in a single YAML file.

```yaml
policy:
  allow: [read:*, test:*, lint, format]
  ask:   [install:*, git:push, write:file]
  block: [deploy:production, ci:config, billing:*]
```

---

## Why

Coding agents (Claude Code, Codex, Cursor, etc.) are powerful — but they need guardrails. Without a policy, an agent might:

- Push to production without review
- Modify CI/CD configuration
- Install unvetted dependencies
- Expose secrets or credentials

**Agent Safety Policy** gives you a declarative, version-controllable boundary file that any agent or tool can read and enforce.

---

## Installation

```bash
pip install agent-safety-policy
```

Or from source:

```bash
git clone https://github.com/oblivionlabz/agent-safety-policy.git
cd agent-safety-policy
pip install -e .
```

---

## Quick Start

### 1. Create a policy file

Save as `policy.yaml`:

```yaml
policy:
  version: 1
  allow:
    - read:*
    - test:*
    - lint
    - format
    - diff
    - status:git
  ask:
    - install:*
    - git:push
    - git:commit
    - write:file
    - write:patch
    - delete:file
    - exec:shell
    - network:fetch
  block:
    - deploy:production
    - ci:config
    - secrets:expose
    - exec:root
    - billing:*
```

### 2. Check an action

```bash
# Allowed → exit 0
agent-safety-policy check read:docs
# prints: allowed

# Needs approval → exit 1
agent-safety-policy check install:requests
# prints: needs_approval

# Blocked → exit 1
agent-safety-policy check deploy:production
# prints: blocked
```

### 3. Batch-check actions from a file

```bash
cat > actions.txt <<EOF
read:docs
test:unit
install:requests
git:push
deploy:production
EOF

agent-safety-policy batch actions.txt
```

Output:

```
read:docs                     allowed
test:unit                     allowed
install:requests              needs_approval
git:push                      needs_approval
deploy:production             blocked
```

### 4. List all rules

```bash
agent-safety-policy list
agent-safety-policy list --section block
```

---

## Policy Format Reference

| Section  | Meaning | Example |
|----------|---------|---------|
| `allow`  | Agent may perform autonomously | `read:*`, `test:*`, `lint` |
| `ask`    | Agent must ask for human approval | `install:*`, `git:push` |
| `block`  | Forbidden regardless of context | `deploy:production`, `billing:*` |

**Wildcards**: Use `*` glob patterns — `read:*` matches `read:code`, `read:docs`, etc.

**Resolution order** (first match wins):
1. `block` → **BLOCKED**
2. `ask` → **NEEDS_APPROVAL**
3. `allow` → **ALLOWED**
4. Unlisted → **NEEDS_APPROVAL** (safe default)

---

## Environment Variable

Set `AGENT_SAFETY_POLICY` to point to your policy file so you don't need `--policy` every time:

```bash
export AGENT_SAFETY_POLICY=~/.config/agent-safety-policy.yaml
```

---

## Python API

```python
from agent_safety_policy import Policy, Verdict

policy = Policy.load("policy.yaml")

# Single check
result = policy.check("git:push")
print(result)  # Verdict.NEEDS_APPROVAL

# Batch check
results = policy.check_batch(["read:docs", "deploy:production"])
# [Verdict.ALLOWED, Verdict.BLOCKED]

# Use in your agent loop
if policy.check(action) is Verdict.ALLOWED:
    execute(action)
elif policy.check(action) is Verdict.NEEDS_APPROVAL:
    prompt_user(action)
else:
    reject(action)
```

---

## Integration with Agent Frameworks

### Claude Code / Codex

Add a pre-execution hook that calls `agent-safety-policy check <action>` before running any tool.

### Cursor / Continue

Use the Python API in your agent's tool validation layer:

```python
from agent_safety_policy import Policy

policy = Policy.load("policy.yaml")

def before_tool_call(tool_name, args):
    action = f"{tool_name}:{args.get('subcommand', '*')}"
    return policy.check(action)
```

### CI/CD Pipeline

```yaml
# .github/workflows/check-agent-actions.yml
- name: Check agent safety policy
  run: |
    pip install agent-safety-policy
    agent-safety-policy check "deploy:production"
```

---

## Sample Policy

A complete sample policy is included in the repo: [`sample.policy.yaml`](./sample.policy.yaml)

---

## License

MIT — free for any use. Open source from [oblivionlabz](https://github.com/oblivionlabz).
