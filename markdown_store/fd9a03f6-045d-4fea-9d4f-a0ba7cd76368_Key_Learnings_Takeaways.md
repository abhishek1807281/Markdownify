KEY LEARNINGS &
TAKEAWAYS

SECTION 1 · FROM: CODE REVIEW GUIDE

AI Instruction Files — What to Create & Where

What are AI instruction files?

AI instruction files tell your coding agent how your project works — its conventions, rules, and structure —

before it writes a single line of code. Without them, the AI has no context and produces generic output that

doesn't match your codebase. Different tools read different files, so knowing which file goes where is

essential.

Universal files — work across most AI IDEs

These files are read by the widest range of AI tools. Always create them first.

File

What to put in it

Use for

README.md

Project overview, architecture, setup instructions.

All IDEs

The AI reads this first to understand what the project

does before anything else.

AGENTS.md

Rules for AI agents — coding conventions, folder

Claude Code, Cursor,

structure, how to run tasks, what the agent must

Windsurf, Codex

NEVER do.

CLAUDE.md

Claude Code only. Explains your architecture

Claude Code only

decisions and specifically how Claude should

approach editing and extending your code.

What every AGENTS.md must include

4 Project Overview — what the project does and the tech stack

4 Repo Structure — folder layout so the agent navigates efficiently

4 Setup & Run — how to install dependencies and start the app

4 Testing Instructions — how to run tests and check coverage

4 Code Style & Conventions — formatter, linter, naming rules

4 Agent-Specific Rules — what the agent must NEVER do (most important section)

Rules that actually stick

n Vague: 'Write clean code'
n Clear: 'NEVER use Tailwind CSS. Use plain CSS only — no exceptions.'

n Vague: 'Be careful with secrets'
n Clear: 'NEVER hardcode any credentials. Always use process.env.'

Example — AGENTS.md rules block

Use TypeScript strict mode

Follow feature-based folder structure

API calls must go through the service layer

Never hardcode credentials — use process.env

Always write tests for new endpoints

IDE-specific files — one file per tool

These files are only read by their specific IDE. If your team uses multiple editors, you may need more than

one. They contain the same type of rules as AGENTS.md but are written in the format each tool expects.

File

IDE / Tool

What to put in it

.cursorrules

Cursor IDE

Coding style, naming rules, do/don't

instructions. Example: 'Always use functional

React components. Avoid inline styles. Use

hooks for state.'

.windsurfrules

Windsurf (Codeium)

Same structure as .cursorrules — coding

conventions and agent behaviour rules specific

to Windsurf.

.github/copilot-instructio

GitHub Copilot

Project patterns, preferred libraries, testing

ns.md

strategy. Applies to Copilot Chat and Agent

Mode — not inline autocomplete.

Example — .cursorrules block

Always use functional React components

Avoid inline styles — use CSS modules or plain CSS

Use hooks for all state management
No default exports — use named exports only

Knowledge files — give AI deeper project context

These /docs/ files go beyond rules — they give the AI real understanding of your system. Advanced AI tools

index them automatically. The more context you provide, the less you have to repeat yourself in every

prompt.

File

What to document inside

/docs/architecture.md

System design — how major components connect, which services

talk to each other, key design decisions and why they were made.

/docs/api.md

API endpoint reference — routes, request/response shapes, auth

requirements, error codes. Helps AI generate accurate API calls

without guessing.

/docs/conventions.md

Coding standards — naming patterns, file organisation, import order,

error handling approach, and testing conventions used across the

project.

Key developer takeaways

l Keep instruction files short and specific. Long files cause critical rules to get buried and ignored.
l Always include a before/after code example for your most important rules — AI follows examples far
more reliably than abstract instructions.
l Ask the agent to plan before coding: 'List the files you will create/modify and confirm the rules you will
follow.'

l If your team uses multiple IDEs, maintain both AGENTS.md (universal) and the IDE-specific file for
each tool.

SECTION 2 · FROM: CODE REVIEW GUIDE

Never Hardcode — Environment Variables Rule

Why this matters

When secrets are committed to a repo, they are permanently in version history — even if you delete them

later. AI agents will reproduce hardcoded values from existing code patterns unless explicitly told not to.

Node.js — BAD

const apiKey = "sk-abc123";

Node.js — GOOD

const apiKey = process.env.API_KEY;

Python — BAD

api_key = "sk-abc123"

Python — GOOD

api_key = os.environ.get("API_KEY")

Add this block to your AGENTS.md

## Environment Variables

NEVER hardcode API keys, secrets, tokens, or passwords.

ALWAYS use: process.env.YOUR_VAR (Node) or os.environ.get('VAR') (Python)
New variables ﬁ add to .env.example with placeholder. Never commit .env.

l Add .env to .gitignore — only commit .env.example with placeholder values.
l Use tools like detect-secrets (free) to auto-scan every commit for leaked credentials.

SECTION 2B · TOKEN MANAGEMENT

Rule Files & Bug Reporting — Hidden Token Costs

Rule files like AGENTS.md, .cursorrules, CLAUDE.md, and system prompts are injected into every AI

request as context. This means they silently consume tokens on every single call — most developers don't

realise this is happening until costs spike.

How rule files affect token usage

Rule File Size

Impact

Risk

Small & structured (under 100

Low token overhead per request

Low

lines)

Medium (100–500 lines)

Moderate overhead — rules may start competing

Medium

for context space

Large (500+ lines)

High overhead on every call — critical rules get

High

buried and missed by the model

Best practices — keep rule files lean

l Keep rule files small and structured. Every line you add is sent with every request. Treat your
AGENTS.md like production code — review it, trim it, remove outdated rules.
l Split by domain. Instead of one large file, create separate rule files — one for core conventions, one
for frontend, one for backend, one for security. Load only what the current task needs.
l Use bullet points and version your rules. Structured, scannable rule files are parsed more reliably
by the model than long paragraphs. Add a version comment at the top so your team knows when it was

last updated.
l Load only relevant rules per task. For a UI fix, inject only the frontend rule file. For an API change,
inject only the backend rules. Avoid injecting everything by default.

How bug reporting style affects tokens

The way you describe a bug to an AI agent directly controls how many tokens are consumed to fix it. Vague

reports create back-and-forth conversation loops — every follow-up question and re-explanation adds

tokens.

Bug Report Style

What happens

Token cost

Specific — includes error

AI focuses on limited context. Fixes on the

Low — fast fix

message, file name, line

first attempt with no follow-up questions.

number, and code snippet

Vague — 'it's broken' or 'the

AI asks follow-up questions. Multiple

High — slow fix

login doesn't work'

iterations. Context grows with each message.

What a specific bug report looks like

n Vague: 'The login is broken'

n Specific: 'Getting a 401 Unauthorized error in auth/login.js on line 42. The JWT token is being
generated but the Authorization header is not being attached to the response. Error: Cannot read

properties of undefined (reading token). Happens only when the user object has no role field set.'

Key takeaway: Rule files are hidden prompts — every byte you add costs tokens on every call. And

clear bug descriptions eliminate the back-and-forth that silently doubles your token usage. Lean

rules + precise debug inputs = lower cost, faster fixes, more accurate output.

SECTION 3 · FROM: CODE REVIEW GUIDE + STRATEGY REPORT

Use the Right AI Model — Control Your Costs

The cost problem

Both documents flag token cost escalation as a real risk. Every vague prompt, incorrect generation, and

correction round burns tokens. The fix is matching model to task and structuring prompts tightly.

Task Type

Use This Model

Why

Boilerplate, CRUD, scaffolding

Haiku (cheapest)

Simple patterns, no deep reasoning

Business logic, algorithms

Sonnet (mid-range)

Balanced cost and capability

Architecture, complex security

Opus (expensive)

Requires deep reasoning

Code review, explanation

Sonnet

Good comprehension at lower cost

5 practical cost-cutting strategies

l Be specific in prompts. 'Create a login form using plain CSS, read DB creds from process.env, write
a Jest test' beats 'Create a login form.' Specific = fewer correction rounds = fewer tokens.
l Break tasks into small chunks. Don't say 'Build the entire auth system.' Say: Step 1 — User model.
Step 2 — Login route. Step 3 — UI. Step 4 — Tests. Accuracy improves dramatically.
l Use prompt caching (API users). Anthropic charges ~90% less for cached tokens. Send your
AGENTS.md rules once as a cached system prompt, then send small fresh user prompts each time.
l Use linters instead of AI for rule enforcement. Running eslint or detect-secrets costs zero tokens.
AI should write code; tools should enforce rules.
l Never ask AI to fix its own vague output. Clarify the task upfront. Back-and-forth correction is the
most expensive token pattern.

SECTION 3B · MODEL STRATEGY

Using Cheaper AI Models — When They Work & When They
Don't

Cheaper AI models can generate good code when prompts are clear and specific. Knowing exactly where

they shine and where they fall short lets you get the most out of lower-cost models without sacrificing quality

on tasks that need it.

n Works well for

Common patterns — Axios auth, CRUD, React

forms

Large architecture decisions

n Struggles with

Boilerplate code and file scaffolding

Complex state management

Small fixes and simple refactoring

Multi-file refactors

Following clear, step-by-step instructions

Edge cases, security logic, unclear bugs

Example — what a good cheap-model prompt looks like

Task: Create an Axios instance with JWT auth, refresh token interceptors, and error handling.

Why it works: The stack is named (Axios), the pattern is common, the structure is clear

(interceptors, error handling), and there are no ambiguous business rules. A cheaper model handles

this reliably with a well-scoped prompt.

Best approach — tiered model strategy

Model Tier

Use for

Examples

Cheap (Haiku)

UI, boilerplate, small fixes

React forms, CRUD endpoints, CSS

layout, README generation

Strong (Sonnet /

Architecture, complex

Auth flows, multi-service design,

Opus)

debugging, security

performance issues, edge case logic

Prompt tips for cheaper models

l Always specify the stack — name the framework, library, and language explicitly.
l Define the structure you expect — folder layout, function signature, file name.
l Include token flow and auth details when dealing with any auth-related code.
l Spell out error handling requirements — what should happen on failure, timeout, or 4xx/5xx.
l Call out edge cases explicitly — empty arrays, null values, unauthenticated users.

Takeaway: Prompt clarity improves cheap model output significantly — but complex problems

genuinely need stronger models. Use cheap models to move fast on routine work, and invest

stronger models where correctness and reasoning depth actually matter.

SECTION 4 · FROM: CODE REVIEW GUIDE + STRATEGY REPORT

Human Code Review — Still Non-Negotiable

Why AI cannot replace human review

AI does not understand your business logic. It knows how to write code — not why your specific

rule exists. It produces technically valid code that does the completely wrong thing for your business,

and it looks clean on the surface.

Code Type

Review Level

Why

Simple CRUD / boilerplate

Light

Check structure and naming

Business logic

Deep

Verify correctness against real

requirements

Auth / Security

Mandatory strict

Never skip — zero tolerance

Database queries

Careful

Check for injection risk and performance

Payment / Financial

Full human ownership

AI assists only — human owns and signs off

UI / Styling

Quick check

Verify CSS rule compliance from

AGENTS.md

The ideal developer + AI workflow

Step 1

You write the task clearly with all constraints

Step 2

Step 3

Step 4

Step 5

Step 6

Step 7

AI generates code following AGENTS.md rules

ESLint + detect-secrets + Snyk run automatically

AI-assisted review tool (CodeRabbit/Qodo) adds comments on

PR

You review flagged issues + business logic

You approve and merge to production

Sentry + Datadog monitor runtime behavior

SECTION 5 · FROM: CODE REVIEW GUIDE

Your Free Tool Stack — Start Here

This combination covers ~80% of what paid tools offer at zero cost. Use this as your baseline before

spending anything.

Tool

Purpose

ESLint / Pylint

Code style, syntax errors, bad patterns

Cost

Free

detect-secrets

Finds hardcoded API keys and credentials on every

Free

commit

Snyk

Security scanning — 200 tests/month free

Free tier

CodeRabbit

AI-assisted PR review and inline comments

Free (open source)

Jest / Pytest

Unit and integration testing

GitHub PRs

Approval gates, review workflow

Free

Free

Sentry

Runtime error tracking — 5,000 errors/month free

Free tier

When to upgrade to paid tools

l Solo / side project ﬁ free stack is completely sufficient.
l Small team (2–5 devs) ﬁ free tiers plus consider Snyk paid for deeper security.
l Growing team (5–20 devs) ﬁ SonarQube + Sentry paid tiers become worth it.
l Enterprise / compliance required ﬁ full paid stack is justified.

SECTION 6 · FROM: FULL-STACK STRATEGY REPORT

Strategic Risks Every Developer Must Know

The strategy report identifies risks that individual developers can directly influence. These are not just

leadership concerns — they affect your code and your team every day.

Data Privacy & IP Exposure

Sharing proprietary code with external AI tools may expose intellectual property. Even your IDE extensions,

logs, and screenshots can be leakage points — this is called shadow IT risk. Use enterprise AI plans that do

not train on your data, and never paste customer data or internal business logic into public AI tools.

Code Quality & Security

AI output can contain inefficiencies, anti-patterns, or security vulnerabilities — and it presents them confidently.

AI doesn't signal uncertainty. Run automated scanning (Snyk, Semgrep) on every PR and treat AI output as a

first draft, never a final product.

Over-Dependency Risk

Heavy AI reliance weakens deep problem-solving skills, especially for junior engineers who skip foundational

learning. Use AI to accelerate work you already understand — not to replace understanding. Code review

enforced by senior devs is the mitigation.

Model Output Inconsistency

Different AI models produce different code styles and quality levels, leading to inconsistent codebases across

teams. Fix this with AGENTS.md — define architecture standards and approved model tiers centrally so the

whole team uses the same constraints.

Same functionality — different model output without style rules:

n Without AGENTS.md — 11 lines

function isEvenVerbose(num) {

if (typeof num !== "number") {

return false;

}

if (num % 2 === 0) {

return true;

} else {

return false;

}

}

n With AGENTS.md — 1 line

const isEvenShort = (num) =>

typeof num === "number"

&& num % 2 === 0;

SECTION 7 · COMBINED TAKEAWAYS

The 8 Things to Walk Away With

1

2

3

4

5

AGENTS.md is not optional.

If your team uses Claude Code or Codex and doesn't have an AGENTS.md, the AI is operating

without guardrails. Set it up today — the template in Section 1 takes under 30 minutes.

Secrets never go in code.

No exceptions. Use process.env or os.environ. Add detect-secrets to your CI pipeline so this is

enforced automatically, not by memory.

Match model to task to control cost.

Haiku for CRUD. Sonnet for logic. Opus for architecture. Using the wrong model tier is the single

fastest way to burn your AI budget.

Human review is not optional.

AI writes fast and confidently — including wrong code. Business logic, security, auth, and

financial code require a human reviewer with real accountability.

Break every task into small chunks.

Both documents agree: smaller, specific tasks produce dramatically better AI output than large

vague ones. This also reduces tokens wasted on correction rounds.

6

7

8

Your free tool stack is enough to start.

ESLint + detect-secrets + Snyk (free) + CodeRabbit + Jest + Sentry free tier covers 80% of what

enterprise paid tools offer. Don't pay until you've outgrown free.

AI is changing your role, not removing it.

The strategy report frames this clearly: engineering work is shifting from implementation to

orchestration. The value of architects, reviewers, and senior engineers is going up, not down.

Data privacy is a daily developer concern.

Every time you paste code into an AI tool, consider what's in it. Shadow IT risk is real. Use

enterprise plans with no-training guarantees for anything proprietary.

Sources: AI Agents & Code Review Guide (Developer DOCX) · AI Usage in Full-Stack Development Strategic Summary (PDF) ·
February 2026

