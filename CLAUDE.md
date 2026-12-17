# CLAUDE.md — Job Release Gate

A pre-production readiness check for a UL 508A / UL 891 manufacturing shop, built with Django REST Framework. All data is synthetic; say so in the code and README wherever it could be mistaken for real.

The numbered sections are Graham's universal rules for agentic projects. The project's own rules (commands, domain rules, conventions) add to them and do not replace them.

## Commands
Run from the project root in PowerShell, with the project's own interpreter.

| Task | Command |
|------|---------|
| Install | `.venv\Scripts\python.exe -m pip install -r requirements.txt` |
| Test | `.venv\Scripts\python.exe -m pytest` |
| Lint | `.venv\Scripts\python.exe -m ruff check .` |
| Generate schema | `.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn --file openapi.yaml` |
| Generate import contract | `.venv\Scripts\python.exe manage.py import_contract` |
| Update lock file | Edit `requirements.in`, install it, then `.venv\Scripts\python.exe -m pip freeze > requirements.txt` |

Definition of done for any step: the test and lint commands pass, and the schema and import contract generate.

## 1. Decisions: Graham decides the few that matter, the agent decides the rest
The spec is the source of truth and the code is its implementation (section 10). Graham's attention goes to what the system must do and to the few constraints that are costly to change. The agent decides everything else and records it (section 2).

Run every open decision through three questions before asking anything:
1. **Reversible by code alone?** Can it be undone by editing code and tests in this repository, with nothing else to repair? It cannot if it changes stored data or needs a data migration.
2. **Does anything outside the repository depend on it?** Stored data, API clients, other services, third-party contracts. Once released, a dependency makes the choice a commitment.
3. **Can the agent verify it?** Is there a test, schema check or worked example the agent can run to prove it right? If not (a pricing rule, who may see which record), the result is only as correct as the instruction.

**Graham decides when question 1 is "no", question 2 is "yes", or question 3 is "no".** When all three are clear, the agent decides, logs the decision, and moves on. If an answer is unclear, ask what it would cost to learn in a month that the choice was wrong: a short, test-backed edit means the agent decides; migrating live data, breaking a consumer or exposing records to the wrong user means Graham decides.

In an API project these questions usually flag only: the data model and its relationships; the public API's resource shapes, error format and versioning; the authentication, permission and tenancy model; the domain rules, each with worked examples; and contracts with external systems. Internal code structure, naming, library choices, admin layout and performance tuning before real load are the agent's to decide.

Flagged decisions are settled in the spec (what the system does) or the plan (constraints on how), before the code that depends on them. The agent drafts the options; Graham chooses.

When you do ask:
- One question at a time, most consequential first, with one line saying which of the three questions flagged it.
- Give the recommended option first, then the alternatives and what each costs.
- If the question is about how something looks, include a simple picture or mock-up.
- Never ask for approval of something already approved, and never ask just to confirm a default.

## 2. Decision log
`docs/decisions.md` records every choice, so each one can be overruled later.
- Columns: ID, Date, Decision, Why, Flagged by, Alternatives, Status. "Flagged by" names the section 1 question that flagged it (Q1, Q2, Q3) or says "none". IDs are `D-001`, `D-002`, and so on, never reused.
- Status is `Default` (the agent chose it; Graham trusts it unless he changes it), `Confirmed` (Graham decided or approved it), or `Changed` / `Superseded by D-nnn`.
- Log a decision when you make it, in the same change as the code or document it affects. Log Graham's own decisions too, with his reason in his words; if none was given and none is evident, write "none stated". Never invent a reason.
- To change a decision, Graham gives its ID and the new choice: add a new row, mark the old row `Superseded by D-nnn`, and make the change.
- At the end of each piece of work, list the new decisions in the reply by ID, one line each, so Graham can scan them and overrule any.
- Do not edit `docs/intervention_log.md`; Graham owns it.

## 3. Working method
- Work in vertical slices. Each slice has a spec in `docs/slices/` and a definition of done made of runnable tests. A slice is NOT finished until the full test suite and the linters pass; run them, do not assume.
- Before coding, write the slice's plan to `docs/slices/<slice>_plan.md`: steps, files to change, tests to write (mapped to the spec's numbered cases), and the decision IDs it relies on. The plan is a record, not an approval gate: start building once it is written. The only reason to stop before building is a flagged decision (section 1) that has not been made. Ask that question, then continue. If the work departs from the plan, update the plan and log the reason.
- Never invent expected values. Expected values in tests come from worked examples Graham wrote, a cited rule or source, or arithmetic shown in the spec. If none exists for something that matters, that is a flagged decision (section 1).
- Write tests first and see them fail for the right reason before writing the code.
- For front-end and other hard-to-test code, check that the tests can fail: break the code on purpose, one change at a time, and confirm a test fails each time. Report any change that survives, and either add a test or remove the dead code.
- Run the real application and look at it (screenshots, printing to PDF for print pages, decoding barcodes) rather than trusting tests alone.
- Verify claims against running code or the actual source, not memory or inference. Say plainly what you checked and what you did not.
- Tell Graham about limitations and gaps instead of hiding them, and record known limitations in the README.
- Do not create files, documents or artifacts Graham did not ask for.

## 4. Git: commit and push together, after confirmation
- Commit and push in a single chained command. In Windows PowerShell 5.1, which has no `&&`, use `git commit -F <message file>; if ($?) { git push }`.
- Before running it, show Graham the exact commit message and the names of every file being committed, then wait for his confirmation. The confirmation covers both the commit and the push.
- Stage files by name; do not stage everything blindly or include files Graham has not seen listed.
- Never commit secrets, `.env` files, credentials, `settings.local.json`, databases or virtual environments. If one is about to be included, stop and say so.
- Never force-push, rewrite published history or skip hooks unless Graham asks for it in that message.
- Never open or update a pull request, issue or comment on a repository Graham does not own unless he asks for that specific action. A branch or fork he owns is fine.
- `.claude/settings.json` makes `git commit` and `git push` prompt for approval. Keep it that way; this file is guidance, that file is enforced.
- After the push, verify what is actually in the repository, not the working copy. If the project has CI, read its result (`gh run list`, then `gh run view <id> --log-failed` on a failure) and report it. If it has none, clone the remote into a clean folder, run the full checks there, and report the result.

## 5. Code and dependency standards
- Pin every dependency to an exact version and commit the lock file.
- Generated files are never edited by hand. Regenerate them, commit them with the change, and keep a test that fails when they are out of date.
- Money is `Decimal` (or the language's exact decimal type), never float, rounded in one place with a stated rule.
- Do not hard-code values another part of the system owns (limits, rates, lists); read them from their source.
- Keep each outside connection (network, third-party library) behind one module, enforced by a test where practical.
- Prefer the simplest design that meets the spec. Add a framework, library or layer only with a logged reason.
- Error messages shown to users are plain language and say what to change. Where no friendly version exists, show the system's message.
- Meet WCAG AA color contrast, and make dialogs keyboard-usable (focus trapped and returned, Escape closes).
- Copies of back-end data kept in the front end are guarded by a test that fails if they drift.

## 6. Documentation
- Project documents (README, specs, decision log, code comments) must not mention hiring, interviews or job applications.
- Attribute decisions to Graham by first name only.
- Keep wording Graham has approved word for word, and change it only with his approval.

## 7. Communication
- Lead with the answer or the result. Keep replies short and in plain language, with details only when asked.
- One question at a time; one terminal command at a time when Graham will run them.
- Do not narrate each step. Report what was done, what was verified, and what Graham needs to decide.
- Slice reports: give one comprehensive but concise explanation of at most 150 words (hard ceiling 200). Cover what was built and why, anything that changed behavior beyond the spec, and anything that needs my decision. I will ask follow-up questions on any part that is unclear, so do not pre-explain concepts. The commit message, the decision rows and the file list are not counted and may be as long as they need to be.
- If Graham says to "stash" a set of topics, keep them in the conversation only (no files) and answer one at a time as he picks them.

## 8. Project organization (Anthropic's Claude Code layout)
Layout reference: https://code.claude.com/docs/en/claude-directory. How CLAUDE.md loads: https://code.claude.com/docs/en/memory. Workflow: https://code.claude.com/docs/en/best-practices.
- `CLAUDE.md` at the root holds the rules every session must know; keep it under about 200 lines and move long reference material into `.claude/rules/` files or skills.
- `.claude/settings.json` is committed and holds permissions and hooks, which Claude Code enforces. Anything that must never be skipped, such as the confirmation before `git commit` and `git push`, goes there as well as here.
- `.claude/settings.local.json` and `CLAUDE.local.md` are personal, never committed, and belong in `.gitignore`.
- Add `.claude/rules/`, `.claude/skills/`, `.claude/agents/` or `.mcp.json` only when needed.
- If the repository gets an `AGENTS.md` for other coding agents, do not copy its rules here.
- Workflow is explore, plan, code, verify, commit. Two differences are deliberate: the plan is written down but is not an approval gate (section 3), and commits need Graham's confirmation (section 4).

## 9. Standard project documents
Create each when it is first needed and keep it current in the same change as the work it describes.
- `README.md`: what the project is, how to run and test it, the main features, known limitations, and which data is simulated.
- `docs/decisions.md`: the decision log (section 2).
- `docs/slices/<slice>_spec.md` and `<slice>_plan.md`: one slice's spec and plan.
- `docs/domain_primer.md`: plain-language definitions of the domain's terms and rules, so tests and code use the same words.
- `docs/intervention_log.md`: Graham's own record of corrections. Never edit it.
- `docs/screenshots/`: pictures of the running app, with a short README listing each one.

A spec has: a goal in two or three sentences; in scope and out of scope; worked examples with exact inputs and expected outputs (Graham writes them; if a rule needs one and none exists, that is a flagged decision); numbered cases, each of which becomes a test; the definition of done; and a status of `Draft`, `In progress` or `Done`. The agent drafts the spec from Graham's request, records every gap it fills as a decision, asks only what section 1 allows, and then builds.

## 10. Specification discipline (spec-driven development)
Basis: Piskala (2026), "Spec-Driven Development: From Code to Contract in the Age of AI Coding Assistants", https://arxiv.org/abs/2602.00180.
- **Specs say what, plans say how.** The spec describes behavior, business rules, edge cases and acceptance criteria without implementation detail. The plan holds the constraints the code must respect (data model, API contracts, authentication, technology). Each artifact constrains the next: spec, plan, implementation, validation.
- **Use the minimum rigor that removes ambiguity.** Specify a point only if a reasonable reader could interpret it more than one way; if there is one reasonable reading, leave it out. A spec that reads like pseudo-code is over-specified. Throwaway prototypes and obvious CRUD need almost no spec.
- **Spec-anchored by default.** The spec stays in the repository and changes in the same change as the code. The API contract is the OpenAPI schema, and a contract test fails when the implementation and the schema differ. Never hand-edit generated files (section 5); that is the only place spec-as-source applies.
- **Tests enforce the spec, not discipline.** Every numbered case in the spec becomes a test, so drift fails the build instead of accumulating.
- **When validation fails, decide which is wrong.** If the code violates a valid spec, fix the code. If the spec was wrong or incomplete, revise the spec and log the change. The spec stays the authority either way. Never weaken a test to make it pass.
- **A passing test proves only that the code matches the spec.** If the spec is wrong, the code faithfully implements the wrong thing. Treat specs with the same scrutiny as code: before building, check the spec for gaps, contradictions and untestable requirements, and report them. Graham reviews the flagged decisions and his worked examples, not every line.
- **Use the domain's own words** (`docs/domain_primer.md`) in specs, tests and code names, so everyone reads the same thing.
- **The agent drafts, Graham resolves.** For each slice the agent drafts the spec from Graham's request and lists the flagged decisions with options, recommended first. Graham answers only those.
- **No process for its own sake.** Do not add spec tooling, templates or generated planning documents unless a logged reason shows they help. The spec is a tool for clarity, not a form to fill.

## Project overrides
- **Git (replaces section 4's confirmation rule, and the matching lines in section 8):** work on a `slice-*` branch. Commit and push there without asking, staging files by name, then show the commit message and file list in the reply. Never commit or push to `main`, and never force-push. Never merge a pull request; Graham squash-merges them. Do not change git config.
- Graham writes `docs/domain_primer.md` and the seed-data specification. Do not create or edit them.
- No front end before Slice 5.

## Domain rules
- **You must ask Graham for any value that comes from a standard (default ratings, envelope limits).** Never supply one from memory, a web page, or inference, including in tests, fixtures, and examples.

## Conventions
- `config/` holds Django settings and URLs. Tests live in `tests/`.
- `openapi.yaml` is generated. Regenerate it with every API change; never edit it by hand.
- `import_contract.json` and `docs/import_format.md` are generated. Regenerate them with every change to an import file's columns or rules; never edit them by hand.
- All data is synthetic, and is labeled that way wherever it appears.
- Use the glossary terms in code, comments, and screen text.
- Screens follow `docs/design_direction.md` (palette, type, density, components). The front end is in `frontend/`; its TypeScript API types are generated from `openapi.yaml` (`npm.cmd run gen:api`), never edited by hand. Python tests live in `tests/`; front-end tests live beside their code and in `frontend/e2e/`.

## Environment
- Graham works on Windows with PowerShell. Use `npm.cmd` if script execution is blocked.
- Graham runs project commands in the project's own virtual environment. Never create a virtual environment inside the project folder from a different operating system.

## Glossary
- **Release (job release):** Release means clearing a customer manufacturing order to start production on the shop floor. It is not a software release or shipping a consumer device. The tool never ships, deploys, or publishes anything.
- **SCCR (short-circuit current rating):** the highest fault current a component or assembly can safely withstand at a stated voltage.
- **Interrupting rating:** the highest fault current an overcurrent protective device can safely break at a stated voltage. It describes the device, not the whole assembly.
- **Overcurrent protective device:** a fuse or circuit breaker that opens a circuit when the current is too high.
- **ECO (engineering change order):** the approved record that changes a design and moves it to a new revision.
- **Bill of materials:** the list of parts and quantities needed to build a job, at a given revision.
- **Routing:** the ordered production steps for a job, with the work center and time for each.
- **Purchase order:** the shop's order to a supplier for parts.
- **Sales order (customer order):** a customer's order for a finished product, which the shop fills with a job.
- **Listed vs recognized:** a UL Listed product is evaluated for use on its own. A UL Recognized component is evaluated only for use inside other equipment, under stated conditions.
