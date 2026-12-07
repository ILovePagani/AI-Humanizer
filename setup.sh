#!/usr/bin/env bash
# Run once from the repo root. Makes Claude Code load the skill while you work here.
set -e
mkdir -p .claude/skills
ln -sfn ../../skills/humanizer .claude/skills/humanizer
[ -d .git ] || git init -q
echo "Project skill linked: .claude/skills/humanizer -> skills/humanizer"
echo "To use it in every project: ln -sfn \"\$(pwd)/skills/humanizer\" ~/.claude/skills/humanizer"
