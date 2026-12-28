# Contributing to AgentHat

<p align="center">
  <strong>Built for curiosity. Developed for exploration.</strong>
</p>

Thank you for your interest in contributing to **AgentHat**.

AgentHat is an AI-powered cybersecurity research workstation built to support developers, ethical security researchers, and bug bounty hunters through AI-assisted workflows, research tools, and security analysis.

We welcome contributions that improve the project's functionality, reliability, security, accessibility, and overall developer experience.

Whether you're fixing a bug, improving documentation, proposing a feature, or helping test the application, your contribution matters.

Please review this guide before getting started.

---

## 01 — Getting Started

Before contributing, make sure you:

- Have Git installed and understand basic Git workflows.
- Have reviewed the project's `README.md`.
- Understand the existing application architecture.
- Check existing issues and pull requests.
- Identify whether your proposed change has already been discussed.

### Fork and Clone

1. Fork the official repository.
2. Clone your fork:

   ```bash
   git clone https://github.com/YOUR_USERNAME/AgentHat.git
   ```

3. Enter the project directory:

   ```bash
   cd AgentHat
   ```

4. Add the upstream repository:

   ```bash
   git remote add upstream https://github.com/Alshahriar-07/AgentHat.git
   ```

5. Create a dedicated branch:

   ```bash
   git checkout -b feature/your-feature-name
   ```

### Branch Naming

Use descriptive branch names that communicate the purpose of your changes.

| Prefix | Purpose | Example |
|---|---|---|
| `feature/` | New functionality | `feature/provider-management` |
| `fix/` | Bug fixes | `fix/api-connection` |
| `docs/` | Documentation | `docs/update-readme` |
| `refactor/` | Code restructuring | `refactor/backend-services` |
| `test/` | Testing improvements | `test/api-validation` |
| `perf/` | Performance improvements | `perf/startup-optimization` |

---

## 02 — Development Principles

AgentHat is an evolving project. Contributions should improve the existing architecture rather than introduce unnecessary complexity.

Please follow these principles:

- Understand existing implementations before modifying them.
- Prefer extending existing functionality over duplicating it.
- Keep code modular, readable, and maintainable.
- Avoid unnecessary dependencies.
- Follow established project conventions.
- Handle errors explicitly and provide meaningful feedback.
- Avoid unrelated changes within a single pull request.
- Consider performance, reliability, and security when designing new functionality.
- Do not introduce hardcoded credentials, secrets, or environment-specific assumptions.

### Frontend

When working on the frontend:

- Follow the existing React and TypeScript architecture.
- Build reusable components where appropriate.
- Maintain consistency with the established design system.
- Keep UI logic separate from business logic.
- Handle loading, empty, success, and error states.
- Maintain keyboard accessibility and predictable interactions.
- Avoid unnecessary rendering and performance overhead.

### Backend

When working on the Python backend:

- Follow existing Python conventions.
- Keep business logic separate from API and interface layers.
- Validate incoming data.
- Handle exceptions explicitly.
- Use asynchronous operations where appropriate.
- Avoid blocking operations in asynchronous workflows.
- Keep API contracts consistent.

### Rust and Tauri

When working with native functionality:

- Follow existing Rust conventions.
- Keep native operations separated from frontend logic.
- Apply the principle of least privilege.
- Validate data crossing the frontend/backend boundary.
- Avoid exposing unnecessary system capabilities.
- Handle filesystem and process operations carefully.

---

## 03 — Security Requirements

Security is fundamental to AgentHat.

All security-related contributions must support legitimate, authorized research and defensive use cases.

### Responsible Development

Contributors must not introduce functionality designed for:

- Unauthorized access to systems or accounts.
- Credential theft or secret extraction.
- Unauthorized persistence or stealth.
- Bypassing security controls without authorization.
- Destructive operations against systems outside an approved scope.

### Sensitive Information

Never commit:

- API keys or access tokens.
- Passwords or private keys.
- Personal credentials.
- Private configuration files.
- Sensitive logs or research evidence.

Use environment variables or the project's established secure credential-storage mechanisms.

### AI and Agent Safety

Contributions involving AI agents or automated workflows should consider:

- Prompt injection risks.
- Untrusted tool output.
- Permission boundaries.
- Human approval for sensitive operations.
- Safe handling of files and external inputs.
- Clear execution status and error reporting.

Automation must respect explicitly authorized research scopes and application permission boundaries.

### Vulnerability Disclosure

Do not publish exploitable vulnerability details in public issues before coordinating responsible disclosure.

For security concerns, follow the reporting instructions in `SECURITY.md`.

---

## 04 — Reporting Bugs

Before submitting a bug report:

1. Search existing issues.
2. Check whether the issue is reproducible.
3. Verify that you are using a current project version.
4. Collect relevant logs and environment information.

A useful bug report should include:

| Information | Description |
|---|---|
| Summary | Short explanation of the problem |
| Environment | OS, application version, and relevant dependencies |
| Reproduction | Steps to reproduce the issue |
| Expected Result | What should happen |
| Actual Result | What happens instead |
| Logs | Relevant error messages or logs |
| Evidence | Screenshots or recordings, when useful |

**Important:** Remove API keys, tokens, passwords, personal information, and other sensitive data before sharing logs or screenshots.

---

## 05 — Proposing Features

We welcome ideas that make AgentHat more useful, reliable, and accessible.

A good feature proposal should explain:

- **Problem:** What problem does it solve?
- **Proposal:** What should the feature do?
- **Use Case:** Who benefits from it and how?
- **Integration:** How could it fit into the existing architecture?
- **Dependencies:** Does it require additional packages or services?
- **Permissions:** Does it require additional system access?
- **Security:** What potential risks should be considered?

For large architectural changes, discuss the proposal before starting implementation.

This helps prevent duplicated work and unnecessary architectural complexity.

---

## 06 — Pull Request Guidelines

Before opening a pull request, ensure that:

- Your changes have a clear purpose.
- The implementation follows existing project conventions.
- Relevant tests have been added or updated.
- Existing functionality has not been unintentionally broken.
- Documentation has been updated where necessary.
- No temporary files or debugging code remain.
- No credentials or sensitive information are included.

### Pull Request Workflow

1. Create a dedicated branch.
2. Implement your changes.
3. Run relevant tests and checks.
4. Commit your changes with descriptive messages.
5. Push your branch to your fork.
6. Open a pull request against the official repository's `main` branch.
7. Provide a clear explanation of the implementation.
8. Respond to review feedback and update your branch when needed.

### Pull Request Description

A good pull request should contain:

- **Summary:** What changed?
- **Motivation:** Why was the change necessary?
- **Implementation:** How was it implemented?
- **Testing:** What checks were performed?
- **Screenshots:** Include them for relevant UI changes.
- **Related Issues:** Reference associated issues where applicable.

Keep pull requests focused and reviewable.

---

## 07 — Commit Message Convention

Use clear, consistent commit messages.

Recommended prefixes:

| Prefix | Usage |
|---|---|
| `feat:` | New functionality |
| `fix:` | Bug fixes |
| `docs:` | Documentation changes |
| `refactor:` | Code restructuring |
| `perf:` | Performance improvements |
| `test:` | Tests and testing infrastructure |
| `style:` | Formatting and styling |
| `chore:` | Maintenance and tooling |
| `build:` | Build system changes |
| `ci:` | CI/CD configuration changes |

### Examples

```text
feat: add multi-provider configuration
fix: resolve backend startup failure
docs: improve installation instructions
refactor: simplify agent execution flow
test: add API validation coverage
chore: update development dependencies
```

Write commit messages that describe the actual changes rather than vague descriptions such as `update`, `changes`, or `final`.

---

## 08 — Testing and Quality Assurance

Testing is an essential part of contributing to AgentHat.

Run the relevant checks before submitting your changes.

Depending on the affected components, verify:

**Application**
- Application starts successfully.
- Main workflows operate correctly.
- Shutdown and cleanup behave as expected.

**Backend**
- Relevant Python tests pass.
- API endpoints behave correctly.
- Error handling works as expected.
- Existing functionality remains compatible.

**Frontend**
- Production build completes successfully.
- Relevant frontend tests pass.
- UI interactions behave correctly.
- Loading and error states work as expected.

**Native Layer**
- Rust compilation succeeds.
- Tauri commands behave correctly.
- Native permissions are handled appropriately.

Do not claim that tests have passed unless you have actually run them.

Include relevant test results in your pull request.

---

## 09 — Code of Conduct

All contributors are expected to maintain a respectful and constructive environment.

Please:

- Treat everyone with respect.
- Welcome different perspectives.
- Provide useful and constructive feedback.
- Keep discussions focused on technical improvements.
- Respect other contributors' time and effort.
- Avoid harassment, discrimination, and personal attacks.

Unacceptable behavior may result in moderation or removal from project participation.

---

## 10 — Licensing

By submitting a contribution, you agree that your contribution will be distributed under the same license as the AgentHat project.

Before submitting:

- Ensure you have the right to contribute the code or assets.
- Respect third-party licenses.
- Include appropriate attribution when required.
- Do not submit copyrighted material without permission.

See the project's `LICENSE` file for licensing details.

---

## 11 — Final Notes

AgentHat is actively evolving, and its architecture and capabilities may change over time.

Not every feature proposal or pull request will necessarily be accepted. Maintainers may request additional changes, testing, documentation, or clarification before merging.

Quality, security, maintainability, and meaningful improvements take priority over the size of a contribution.

Thank you for helping build AgentHat.

<p align="center">
  <strong>Built for curiosity. Developed for exploration.</strong><br>
  <sub>AgentHat — An AI-powered cybersecurity research workstation.</sub>
</p>
