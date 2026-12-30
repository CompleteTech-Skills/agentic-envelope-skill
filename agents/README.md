# Agent invocation

`agents/openai.yaml` sets `allow_implicit_invocation` to `false` for Codex. Select `agentic-envelope-skill` explicitly through Codex's supported skill selection mechanism, then follow [SKILL.md](../SKILL.md). This field belongs to Codex's agent metadata; Claude Code, Copilot CLI, Hermes, OpenClaw, OpenCode and Pi do not use it as their invocation setting. For those hosts, follow the host's supported explicit skill selection mechanism and consult its documentation rather than assuming this policy applies.

For a safe local example, ask: “Use `$agentic-envelope-skill` with the bundled synthetic input `examples/client_address_override.ini` and write a fresh local output to `output/invocation-demo.pdf`.” The output path is relative to the skill root; choose a new path if it already exists.

Explicitly invoking the skill authorizes the requested workflow only. It does not approve packaging sensitive material or sending, publishing, or otherwise externally delivering anything. Verify recipient and approval facts before packaging sensitive attachments, and obtain the required approval before any external action; see [SKILL.md](../SKILL.md) for the skill's boundaries.
