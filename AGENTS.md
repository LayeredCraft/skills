# Agent instructions

## Skill checklist for .NET application work

Complete these checks before implementing or reviewing C#/.NET application code or architecture.

- [ ] Open [modern-dotnet](skills/modern-dotnet/SKILL.md) and read its code placement guide and the applicable references. Do this even when the task starts from an existing plan or a new branch. If the skill is missing, stop before implementation and try `find-skills` or the skills installer. If it is still unavailable, ask the user how to proceed.
- [ ] Record missing guidance in the plan, use conservative .NET/C# defaults, and add a task to update the skill. Explain deliberate repository deviations in the plan or PR.
- [ ] If delegating, give each subagent the skill path and require it to read the skill and the named references before editing. Check the resulting diff against those references.

For .NET application PRs, record when the skill was loaded, name the references checked, and list any deviations with their reasons. If the skill was missed before editing, record the completed diff recheck before approval. See the [application checklist and CI checks](skills/modern-dotnet/references/architecture/skill-compliance.md).

## Skills

- Use `git-workflow` for every branch, commit, push, or pull-request task.
- Use `skill-creator` when creating or modifying a skill.
- A skill intended for later deployment with Skills Lock belongs in `skills/<skill-name>/`, never `.agents/`.
- Keep `.agents/skills/` and `.claude/skills/` aligned so every agent runtime has same skills.
- For a repository skill, create both `.agents/skills/<skill-name>` and `.claude/skills/<skill-name>` as symbolic links to `../../skills/<skill-name>`.
- For a skill installed only in `.agents/skills/`, create `.claude/skills/<skill-name>` as a symbolic link to `../../.agents/skills/<skill-name>`.

## Repository conventions

- Follow existing skill layout: each skill has `SKILL.md` with required YAML frontmatter; keep optional resources inside that skill directory.
- Keep changes scoped. Match existing Markdown style and skill conventions.
- Run Markdown formatting for changed `.md` files when available. Inspect final diff for unintended changes.
- Do not commit generated caches, local configuration, credentials, or secrets.
