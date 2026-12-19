zz# Git & GitHub Cheat Sheet

Quick reference for the Agrodesk team. Copy-paste ready.

---

## Setup (one time)

```bash
# Clone the repo to your machine
git clone https://github.com/Agrodesk-AI/Agrodesk-v1.0.git

# Go into the project folder
cd Agrodesk-v1.0

# Set your name and email (shows on commits)
git config user.name "Your Name"
git config user.email "your@email.com"
```

---

## Daily Workflow

### 1. Get latest code from GitHub

```bash
# Download and apply latest changes from main
git pull origin main
```

Use this **every time you start working** so you have the newest code.

### 2. Create a branch for your task

```bash
# Create a new branch and switch to it
git checkout -b auth-03-clerk-jwt
```

Branch name format: `<task-id>-<short-slug>` (e.g. `auth-03-clerk-jwt`, `mob-01-expo-scaffold`).

**Never work directly on `main`.** Always make a branch.

### 3. Check what you changed

```bash
# See which files changed
git status

# See the actual line-by-line changes
git diff
```

### 4. Stage your changes (mark them for commit)

```bash
# Stage specific files
git add src/app/auth.ts src/utils/clerk.ts

# Stage all changed files (careful — review with git status first)
git add .
```

Staging = telling Git "include these in my next save point."

### 5. Commit (save a snapshot)

```bash
# Commit with a message
git commit -m "AUTH-03: verify Clerk JWT in FastAPI"
```

Message format: `TASK-ID: what you did` — short, clear, present tense.

### 6. Push your branch to GitHub

```bash
# First push of a new branch
git push -u origin auth-03-clerk-jwt

# Later pushes (after the first)
git push
```

### 7. Open a Pull Request (PR)

```bash
# Using GitHub CLI
gh pr create --base main --title "AUTH-03: Verify Clerk JWT" --body "Description here"
```

Or go to GitHub → repo → "Compare & pull request" button.

### 8. After PR is merged, clean up

```bash
# Switch back to main
git checkout main

# Get the merged code
git pull origin main

# Delete your old branch locally
git branch -d auth-03-clerk-jwt
```

---

## Branching

```bash
# List all local branches (* = current)
git branch

# List all branches (local + remote)
git branch -a

# Switch to an existing branch
git checkout main
git checkout some-branch

# Create and switch to a new branch
git checkout -b new-branch-name

# Delete a local branch (only if merged)
git branch -d branch-name

# Delete a local branch (force, even if not merged)
git branch -D branch-name
```

---

## Syncing with main (before opening a PR)

```bash
# Make sure your branch has the latest main code
git checkout your-branch
git pull origin main --rebase
```

If conflicts appear: fix them in your editor, then `git add .` and `git rebase --continue`.

---

## Undoing Things

```bash
# Unstage a file (keep the changes, just remove from staging)
git restore --staged filename.ts

# Discard changes in a file (WARNING: loses your edits)
git restore filename.ts

# Undo the last commit but keep the changes
git reset --soft HEAD~1

# See what a file looked like before your changes
git show HEAD:path/to/file.ts
```

---

## Viewing History

```bash
# See recent commits (short format)
git log --oneline -10

# See who changed what in a file
git blame path/to/file.ts

# See changes in a specific commit
git show abc1234
```

---

## GitHub CLI (gh) — Common Commands

```bash
# List open PRs
gh pr list

# View a specific PR
gh pr view 12

# Check out someone else's PR locally to test it
gh pr checkout 12

# Merge a PR
gh pr merge 12 --merge

# Create an issue
gh issue create --title "Bug: login fails" --body "Details here"

# List issues
gh issue list
```

---

## Stashing (save work temporarily without committing)

```bash
# Stash your uncommitted changes
git stash push -u -m "wip: working on auth"

# See your stashes
git stash list

# Apply the most recent stash (keeps it in the list)
git stash apply

# Apply and remove from list
git stash pop
```

Use stash when you need to switch branches but aren't ready to commit.

---

## Quick Reference Table

| What you want | Command |
|---|---|
| Get latest code | `git pull origin main` |
| New branch | `git checkout -b task-id-slug` |
| See changes | `git status` / `git diff` |
| Stage files | `git add file1 file2` |
| Commit | `git commit -m "TASK-ID: message"` |
| Push | `git push` (or `git push -u origin branch` first time) |
| Open PR | `gh pr create --base main` |
| Switch branch | `git checkout branch-name` |
| Update branch from main | `git pull origin main --rebase` |
| Undo last commit (keep changes) | `git reset --soft HEAD~1` |
| Delete local branch | `git branch -d branch-name` |

---

## Rules for This Repo

1. **One branch per ROADMAP task** — name it `<task-id>-<slug>`
2. **Pull and rebase on main** before starting work and before opening a PR
3. **Never push directly to main** — always use a PR
4. **Commit message starts with task ID** — e.g. `AUTH-03: verify Clerk JWT`
5. **Small PRs** — one task per PR where possible

See `AGENTS.md` for the full workflow.
