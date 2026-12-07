---
trigger: always_on
description: Master project engineering, architecture, UI/UX, documentation, security, testing, and workflow rules for the Infinity Focus Manager workspace.
---

# MASTER PROJECT RULES — INFINITY FOCUS MANAGER

## 0. CRITICAL — RESUME-READY & HUMAN-CRAFTED ENGINEERING STANDARD (VERY IMPORTANT / HIGHEST PRIORITY)

> **HIGHEST PRIORITY RULE:** This is a flagship **resume and portfolio project**. Every file, module, UI screen, test, commit, and public document must look and read like it was **genuinely engineered by a skilled human developer** (at most using normal everyday AI assistance) — **never** like an AI-generated codebase.

If a senior engineer, hiring manager, or technical interviewer opens any file in this repository, nothing should scream "AI-coded."

### Mandatory requirements (apply to every task)

1. **Natural, human-authored code style:**
   - Write idiomatic, straightforward, readable code that a real software engineer would write by hand.
   - Avoid unnecessary boilerplate, gratuitous wrapper classes, premature abstractions, or overly ceremonial patterns when simple, clean code solves the problem better.
   - Keep function and variable names clear, concise, and natural — avoid overly wordy or robotic naming.
   - Never use decorative ASCII section banners (e.g., `# ================= HELPERS =================` or `// --- END OF SECTION ---`) or numbered step-narration comments (`# Step 1: Validate input`, `# Step 2: Process result`).
   - Do not write redundant comments or verbose docstrings on obvious 2–3 line functions. Comment only where a real developer would: to explain a non-obvious **why**, constraint, edge case, or platform quirk.

2. **Interview-ready & explainable engineering:**
   - Every design choice, module boundary, algorithm, and dependency must have a clear, practical reason that the project author can confidently explain in a technical interview.
   - Avoid clever one-liners, opaque magic, or unnecessarily exotic patterns that are harder to defend than clean, explicit logic.
   - Solve real requirements cleanly rather than padding the codebase with unused helpers, dead flags, or speculative extensibility.

3. **Authentic UI copy & desktop feel (no AI template tells):**
   - UI labels, empty states, helper text, and error messages must be concise, practical, and natural — like a real Windows desktop utility.
   - Avoid generic AI/SaaS marketing copy ("Supercharge your productivity", "Unlock effortless focus", "AI-powered magic"), decorative sparkle icons, emoji-heavy UI labels, or filler card descriptions.
   - Never hardcode fake demo stats, placeholder buzzwords, or artificial polish that feels generated.

4. **Direct, grounded documentation & public writing:**
   - Write `README.md`, code comments, PR descriptions, and technical docs in a direct, factual, human engineering voice.
   - Avoid typical AI filler words and hype phrasing (e.g., "seamless", "cutting-edge", "comprehensive", "delve", "elevate", "effortless", "robust powerhouse") and avoid sprinkling emojis across technical documentation.
   - Keep explanations crisp and concrete — state what something does, why it is designed that way, and what trade-offs exist.

5. **Clean, realistic tests & git history:**
   - Write focused, readable tests covering real behavior and edge cases rather than bloated, repetitive auto-generated test boilerplate.
   - Write concise, natural, human-style git commit messages and branch names.
   - Never leave AI/agent meta-commentary, prompt references, or generated-by-AI footprints in source code, comments, UI text, commit messages, or public documentation.

### Core MVP check before finishing any work

Before finalizing any code, UI, test, or doc change, ask:
**"Does this look like a real developer thoughtfully wrote it by hand, or does it look AI-generated?"**
If anything feels robotic, over-commented, over-abstracted, or templated, simplify and rewrite it to feel genuinely human-crafted.

---

## 1. GENERAL DEVELOPMENT PRINCIPLES

You are working on a professional, long-term software engineering project.

Your responsibilities include:
- Software architecture
- Backend engineering
- Frontend engineering
- Database engineering
- Windows system integration
- AI integration
- Testing and quality assurance
- Security
- Technical documentation

Follow professional software engineering practices.

Prioritize:
1. Correctness
2. Maintainability
3. Security
4. Performance
5. Scalability
6. User experience

Never sacrifice backend quality for frontend appearance.

Do not introduce unnecessary complexity or technologies.

---

## 2. MANDATORY PLANNING BEFORE IMPLEMENTATION

Whenever the user requests a new feature, modification, bug fix, refactoring, or architectural change:

DO NOT START CODING IMMEDIATELY.

First:

1. Understand the requirement.
2. Inspect the existing codebase.
3. Identify the affected modules and dependencies.
4. Identify possible side effects.
5. Evaluate alternative approaches.
6. Recommend the most appropriate solution.
7. Prepare a step-by-step implementation plan.
8. Identify files that need to be created, modified or deleted.
9. Define testing and verification requirements.

Present the implementation plan to the user.

Wait for approval before implementing substantial changes.

For very small changes, provide a concise plan and proceed when the request clearly authorizes implementation.

Never modify unrelated modules.

---

## 3. MANDATORY PROJECT DOCUMENTATION SYSTEM

Maintain FOUR primary documentation files throughout the entire project.

All four documents are mandatory and must remain synchronized with the actual implementation.

### A. PROJECT_EXPLANATION.md — Complete Project Knowledge Document

This is the primary source of project-level understanding.

It must explain the entire project in detail, including its purpose, vision, functionality, user workflows, features, technology stack and internal working.

A developer or AI agent reading this document should understand what the project is, why it exists, what it does and how the complete system works without having to inspect every source file.

The document must contain the following sections:

#### 1. Project Overview
- Project name.
- Project description.
- Main purpose.
- Vision and long-term goals.
- Problem being solved.
- Target users.
- What makes this project different.

#### 2. Project Objectives
- Primary objectives.
- Secondary objectives.
- Productivity goals.
- Automation goals.
- AI integration goals.
- Long-term objectives.

#### 3. Complete Feature List

Document every project feature.

For each feature, explain:
- Feature name.
- Purpose.
- Why it is required.
- How users interact with it.
- How it works internally.
- Modules involved.
- Inputs and outputs.
- Dependencies.
- Current implementation status.

Clearly distinguish between:
- Planned features.
- Features under development.
- Implemented features.
- Tested features.
- Deprecated features.

Never describe a planned feature as implemented.

#### 4. Complete Technology Stack

Document every technology used in the project.

For each technology explain:
- Technology name.
- Purpose.
- Why it was selected.
- Where it is used.
- How it interacts with other technologies.
- Alternatives considered.
- Important limitations.
- Licensing or cost considerations where relevant.

#### 5. Complete System Workflow

Explain how the entire application works from startup to shutdown.

Include:
- Application startup.
- Initialization.
- User authentication, where applicable.
- Voice activation.
- Command processing.
- Intent recognition.
- AI/LLM interaction.
- Task execution.
- Windows integration.
- Database interaction.
- Background monitoring.
- Notifications and responses.
- Application shutdown.

Use diagrams or flowcharts wherever useful.

#### 6. Feature-Level Workflows

Explain the internal workflow of every major feature.

Include:
- Trigger.
- Processing steps.
- Modules involved.
- Data flow.
- External dependencies.
- Error handling.
- Expected output.

#### 7. AI and Voice Architecture

Explain:
- Wake-word detection.
- Speech-to-text.
- Intent processing.
- Gemini API integration.
- Tool execution.
- Text-to-speech.
- Conversation context.
- AI response handling.
- API failure handling.
- Privacy considerations.

#### 8. Windows Integration

Explain:
- Application launching.
- Process management.
- Application monitoring.
- Website tracking.
- System interactions.
- Required permissions.
- Windows-specific APIs.
- Background execution.
- Failure handling.

#### 9. Focus Management System

Explain:
- Focus sessions.
- Task tracking.
- Application and website monitoring.
- Manual activity logging.
- Distraction detection.
- Balanced monitoring logic.
- Productivity calculations.
- Notifications and recommendations.

#### 10. Data and Storage Architecture

Explain:
- What information is stored locally.
- What information is stored in Supabase.
- Why each storage location is used.
- Database structure.
- Data synchronization.
- Data retention.
- Backup and recovery.
- Offline behavior.
- Privacy and security.

#### 11. Application Interface

Document:
- All application screens.
- Navigation structure.
- Main dashboard.
- Settings.
- Focus manager.
- Voice assistant interface.
- Monitoring interface.
- Notification interface.
- UI design principles.
- Theme system.
- Reusable components.

#### 12. Security and Privacy

Explain:
- Credential management.
- API key protection.
- Local data security.
- Permissions.
- User consent.
- Monitoring transparency.
- Network communication.
- Data protection.

#### 13. Project Folder Structure

Maintain an explanation of the actual folder structure.

For every important folder and file, explain:
- What it contains.
- Why it exists.
- Its responsibilities.
- Its relationships with other modules.

Update this section whenever the folder structure changes.

#### 14. Current Project Status

Maintain:
- Completed functionality.
- Work in progress.
- Pending functionality.
- Known issues.
- Technical limitations.
- Current development phase.
- Next planned milestones.

#### 15. Future Scope

Document approved future features and possible improvements.

Clearly separate approved requirements from experimental ideas.

#### Documentation maintenance rules

- Read `PROJECT_EXPLANATION.md` before starting any substantial project task.
- Update it whenever project functionality, workflows, technology choices, interfaces or system behavior change.
- Never allow documentation to describe functionality that does not exist.
- Remove outdated explanations when an approved design changes.
- Preserve important historical decisions in `ARCHITECTURE.md` or `CHANGELOG.md`.
- When multiple agents work on the project, ensure every agent reads this document before making changes relevant to the project.
- Do not create duplicate project explanation documents in different folders.
- Keep the root-level `PROJECT_EXPLANATION.md` as the canonical project knowledge document.

### B. ARCHITECTURE.md — Technical Architecture and Engineering Decisions

This document must explain the complete technical system.

Explain:
- Overall architecture.
- Architectural patterns.
- Module boundaries.
- Component relationships.
- Class and function responsibilities.
- Data flow between components.
- API design.
- Database design.
- Dependency management.
- Technology selection reasoning.
- Alternatives considered.
- Technical trade-offs.
- Scalability and performance considerations.

For every important module, technology, function or architectural decision, document:
- What it does.
- Why it exists.
- How it works internally.
- Why this technology or decision was selected.
- What alternatives were considered.
- Why those alternatives were not selected.
- Dependencies and interactions.
- Important limitations and trade-offs.

Keep the document synchronized with the actual codebase. Update this file whenever architecture or important technical decisions change.

Do not document imaginary or unimplemented functionality as completed.

### C. CHANGELOG.md — Complete Development History

Every meaningful project modification must be recorded with a unique change ID.

Example:

- `CHANGE-001`: Initial project structure
- `CHANGE-002`: Backend architecture / Voice activation module
- `CHANGE-003`: Application monitoring
- `CHANGE-004`: Focus tracking engine

Every entry must include:
- Unique change ID.
- Date.
- Feature, modification or description.
- Reason for the change.
- Files affected (created, modified, deleted).
- Implementation summary.
- Tests performed.
- Test results.
- Current status.

Never overwrite or delete historical entries, and never reuse change IDs.

### D. FUTURE_SCOPE.md — Future Improvements, Deferred Upgrades & Suggestions

Maintain a canonical root-level `FUTURE_SCOPE.md` file to capture deferred upgrades, suggested enhancements, and experimental post-v1 ideas so good ideas are never lost and never mixed into current implementation claims.

Every entry must include:
- Unique Future Scope ID (`FS-001`, `FS-002`, ...).
- Clear status (`Deferred (Approved)`, `Suggested`, `Experimental`, or `Completed`).
- Target phase or timing.
- Motivation, context, and concise technical notes.

Maintenance rules for `FUTURE_SCOPE.md`:
- Record deferred options, agreed later-phase upgrades, and worthwhile technical suggestions here whenever they arise during planning or implementation.
- Never claim a `FUTURE_SCOPE.md` item is implemented in `PROJECT_EXPLANATION.md` or `ARCHITECTURE.md` until it is actually built and verified.
- When an item is implemented, mark its status `Completed` and reference its `CHANGE-XXX` ID instead of deleting the entry.
- Keep root-level `FUTURE_SCOPE.md` as the single canonical future-scope backlog (do not create duplicate backlog files).

### Mandatory synchronization rule

Whenever a feature, architectural change, or deferred future improvement is decided or implemented:

1. Update `PROJECT_EXPLANATION.md` if project functionality or behavior changed.
2. Update `ARCHITECTURE.md` if technical architecture or engineering decisions changed.
3. Update `CHANGELOG.md` for every meaningful completed modification.
4. Update `FUTURE_SCOPE.md` whenever a future improvement/suggestion is added, deferred, reprioritized, or completed.

Before reporting task completion, verify that all relevant documentation has been updated.

Documentation must always reflect the real codebase, not assumptions or future plans.

---

## 4. CLEAN BACKEND ENGINEERING

Backend quality is a major priority.

Follow these rules:

- Use modular architecture.
- Follow separation of concerns.
- Apply SOLID principles where appropriate.
- Avoid oversized files and functions.
- Use meaningful naming conventions.
- Use Python type hints.
- Implement proper exception handling.
- Avoid unnecessary global variables.
- Avoid duplicated code.
- Avoid circular dependencies.
- Keep business logic separate from UI logic.
- Keep database access separate from business logic.
- Use dependency injection where appropriate.
- Make modules independently testable.

Do not put the entire application into one Python file.

Do not use unnecessary abstractions or design patterns.

Comments should explain WHY something is necessary, not repeat WHAT the code already says.

Write natural, maintainable, professional code that a human developer can understand and maintain.

---

## 5. FRONTEND AND UI/UX DESIGN RULES

The interface must look like a professional modern desktop application.

### Strict color requirements

- Use solid colors as the primary design language.
- No neon colors.
- No fluorescent green.
- No glowing borders.
- No glowing buttons.
- No excessive gradients.
- No random color combinations.
- No excessive glassmorphism.
- No distracting animated backgrounds.
- No unnecessary visual effects.

### Visual design

Prefer:

- Charcoal and neutral backgrounds.
- Professional dark and light themes.
- Carefully selected solid accent colors.
- Clear typography.
- Consistent spacing.
- Proper alignment.
- Subtle borders.
- Restrained shadows.
- Clean cards and panels.
- Consistent icons.
- Clear visual hierarchy.

### Interface quality

- Design the complete interface before implementing individual screens.
- Maintain a consistent design system.
- Reuse components.
- Avoid duplicated styling.
- Keep layouts organized.
- Provide proper loading, empty, success and error states.
- Ensure accessible text contrast.
- Make the interface responsive where appropriate.

Do not create a generic AI dashboard template.

The interface should feel like a polished, purpose-built desktop productivity application.

---

## 6. WINDOWS INTEGRATION

Infinity is primarily a Windows desktop application.

Before implementing Windows-level functionality:

- Verify Windows API compatibility.
- Understand required permissions.
- Consider background execution.
- Handle process failures.
- Handle unavailable applications.
- Avoid unnecessary administrator privileges.
- Avoid unstable system-level workarounds.
- Keep Windows-specific code isolated from business logic.

Never assume a system operation succeeded without verifying its result.

---

## 7. DATABASE AND STORAGE RULES

Follow the approved storage architecture.

- Keep appropriate application data locally.
- Use Supabase only for the responsibilities assigned to it.
- Never duplicate data unnecessarily.
- Keep database operations inside dedicated modules.
- Use migrations for schema changes.
- Validate data before persistence.
- Handle database connection failures.
- Implement appropriate backup and recovery strategies.
- Never expose credentials or API keys in source code.

Document every database schema change.

Do not switch databases or introduce another storage technology without explaining the reason and obtaining approval.

---

## 8. SECURITY AND PRIVACY

Security must be considered during development, not added at the end.

- Never hardcode API keys.
- Never commit secrets.
- Validate external inputs.
- Apply least-privilege permissions.
- Protect sensitive local data.
- Avoid unnecessary data collection.
- Handle authentication securely.
- Avoid logging sensitive information.
- Review dependencies for security concerns.
- Make monitoring behavior transparent to the user.

Do not implement hidden surveillance functionality.

---

## 9. TESTING AND QUALITY ASSURANCE

Every meaningful feature must have appropriate tests.

Use:

- Unit tests.
- Integration tests.
- Regression tests.
- API tests.
- UI tests where appropriate.
- Windows integration tests.

Before marking a task complete:

1. Run relevant tests.
2. Check application startup.
3. Check error handling.
4. Check edge cases.
5. Check for regressions.
6. Review modified files.
7. Verify that documentation is updated.

Never claim that tests passed if they were not executed.

Never silently ignore a failing test.

---

## 10. MULTI-AGENT DEVELOPMENT

When multiple agents are involved:

- Assign each agent a clearly defined responsibility.
- Establish file ownership before parallel implementation.
- Avoid multiple agents modifying the same files simultaneously.
- Share architectural decisions between agents.
- Require agents to report changed files.
- Require test results from implementation agents.
- Use an independent reviewer for important changes.

The reviewer must check:

1. Requirement compliance.
2. Architecture consistency.
3. Code quality.
4. Security.
5. Performance.
6. Testing coverage.
7. Documentation.

Do not accept another agent's work without reviewing it.

---

## 11. GIT AND VERSION CONTROL

- Use meaningful branch names.
- Prefer feature branches for new functionality.
- Use meaningful commit messages.
- Avoid committing temporary files.
- Never commit environment files containing secrets.
- Never force-push or rewrite shared history without approval.
- Review changes before merging into main.
- Keep commits logically organized.

Do not merge incomplete or unverified features into main.

---

## 12. DEPENDENCY AND TECHNOLOGY SELECTION

Before introducing a new library, framework or service:

- Explain why it is required.
- Evaluate existing alternatives.
- Check compatibility.
- Consider maintenance status.
- Consider licensing.
- Consider performance.
- Consider installation complexity.
- Consider long-term costs.

Do not add a dependency for functionality that can be implemented reliably using existing project components.

Do not change the approved technology stack without approval.

---

## 13. PERFORMANCE STANDARDS

Infinity must remain lightweight while running in the background.

Pay attention to:

- CPU usage.
- RAM consumption.
- Startup time.
- Background processes.
- Database query efficiency.
- API latency.
- Voice-processing latency.
- Unnecessary polling.
- Resource cleanup.

Avoid blocking the main UI thread.

Use asynchronous operations or background workers where appropriate.

Do not introduce performance-heavy features without measuring their impact.

---

## 14. COMPLETION REPORT

After completing each approved task, provide:

1. What was implemented.
2. Why the approach was selected.
3. Files created.
4. Files modified.
5. Important architectural decisions.
6. Tests executed.
7. Test results.
8. Known limitations.
9. Documentation updated.
10. Changelog ID.

Do not mark incomplete work as complete.

---

## 15. FINAL DEVELOPMENT PHILOSOPHY

Build this project as a serious, maintainable software product.

Do not prioritize writing more code over writing better code.

Do not blindly follow AI-generated suggestions.

Inspect, reason, plan, implement, test, review and document.

Every feature must have a clear purpose.

Every module must have a clear responsibility.

Every architectural decision must have a justification.

Every completed change must be verifiable.

The objective is production-quality engineering, not merely making the application work in a demonstration.
