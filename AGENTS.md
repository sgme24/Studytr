# G (Study Tracker & Utilities)

## 프로젝트 개요
- Python 기반 순공 타이머(`study_tracker.py`), 학습 데이터(`study_data.json`), 유틸리티 매크로 프로젝트.

<!-- shared-ai-workflow -->
## Shared workflow (Claude Code + Antigravity)

Two agents work in this folder. Both follow these rules.

1. **Start**: read only the last 3 entries of `.ai/HANDOFF.md` (`Get-Content .ai/HANDOFF.md -Tail 40`). Do not read the whole file. Open `.ai/archive/` only if the task needs it. Check `git status`, `git worktree list`, and `git log -5 --oneline`.
2. **Git Worktrees (Parallel Dual Work)**:
   - Root (`G/`, branch `main`): live execution folder (`study_data.json` is git-ignored to protect live user records).
   - Claude Code worktree: `.worktrees/claude` (branch `claude`).
   - Antigravity worktree: `.worktrees/antigravity` (branch `antigravity`).
   - When working in parallel, edit and commit in your own worktree/branch, then merge verified changes into `main` (`git merge claude` or `git merge antigravity` from root) and sync the other branch (`git rebase main`).
3. **While working**: do not overwrite files the other agent marked as in progress. If you must, log why.
4. **Finish**: append one entry at the bottom of `.ai/HANDOFF.md`. Never edit or delete old entries. Format:
   ```
   ## YYYY-MM-DD HH:MM - <Claude Code | Antigravity>
   - Done:
   - Files:
   - Not verified / next:
   ```
   Keep each item to one or two lines. No code or long logs; list file paths only.
   When there are more than 10 entries, move the oldest to `.ai/archive/HANDOFF-YYYY-MM.md` and keep the latest 5 in HANDOFF.md.
5. Plans, decisions and research the other agent needs go in `.ai/` as markdown (e.g. `.ai/plan.md`, `.ai/decisions.md`). Do not leave them only in chat.
6. Write handoff entries in English.
7. Before merging into `main`, run `py -m unittest discover -s tests` (headless; never touches the live `study_data.json`).
<!-- /shared-ai-workflow -->
