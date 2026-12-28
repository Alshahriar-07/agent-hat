# Contributing to AgentHat

First of all, thank you for your interest in contributing to AgentHat!

AgentHat is an AI-powered desktop assistant designed to support developers, security researchers, and bug hunters. Contributions of all kinds are welcome, including bug fixes, feature improvements, documentation, testing, and UI enhancements.

Please read this guide before submitting a contribution.

## 1. Getting Started

Before contributing:

- Make sure you have Git installed.
- Familiarize yourself with the project structure and existing code.
- Check open issues and pull requests to avoid duplicate work.
- Read the README.md for project information and setup instructions.

### Fork the Repository

1. Fork the AgentHat repository.
2. Clone your fork:

   `git clone https://github.com/YOUR_USERNAME/agent-hat.git`

3. Navigate to the project directory:

   `cd agent-hat`

4. Create a new branch:

   `git checkout -b feature/your-feature-name`

Use descriptive branch names, such as:

- `feature/provider-management`
- `fix/api-connection`
- `docs/update-readme`
- `refactor/backend-architecture`

Adjust the repository URL if your fork uses a different name.

## 2. Development Guidelines

Please follow these principles when working on AgentHat:

- Understand the existing architecture before making changes.
- Prefer improving existing implementations over introducing unnecessary alternatives.
- Keep code modular, readable, and maintainable.
- Avoid unnecessary dependencies.
- Do not introduce hardcoded API keys, passwords, or secrets.
- Handle errors properly instead of silently ignoring them.
- Maintain compatibility with the existing application architecture.
- Avoid unrelated changes in a single pull request.

### Frontend

- Follow the existing component structure.
- Keep UI components reusable.
- Maintain consistency with the existing design system.
- Ensure responsive and accessible interfaces where applicable.

### Backend

- Follow existing Python conventions.
- Keep business logic separate from interface and API layers.
- Validate inputs and handle exceptions.
- Avoid unnecessary blocking operations.

### Rust / Tauri

- Follow existing Rust project conventions.
- Keep native operations properly separated.
- Handle application permissions carefully.
- Avoid exposing unnecessary system capabilities to the frontend.

## 3. Security Contributions

Security is an important part of AgentHat.

When contributing security-related functionality:

- Focus on authorized security research and defensive use cases.
- Never introduce features designed to compromise systems without authorization.
- Do not add credential theft, unauthorized access, persistence, or stealth functionality.
- Handle sensitive information securely.
- Never commit API keys, tokens, private keys, or personal credentials.
- Report security vulnerabilities privately rather than publishing exploitable details.

For vulnerability reports, contact the project maintainer through an appropriate private communication channel.

## 4. Reporting Bugs

Before opening a bug report:

1. Check whether the issue has already been reported.
2. Make sure you are using the latest available version.
3. Try to reproduce the problem.

When creating an issue, include:

- A clear and descriptive title.
- Steps to reproduce the issue.
- Expected behavior.
- Actual behavior.
- Relevant error messages or logs.
- Operating system and environment details.
- Screenshots when they help explain the problem.

Avoid including API keys, passwords, personal information, or other sensitive data in reports.

## 5. Suggesting Features

Feature suggestions are welcome.

When proposing a feature, explain:

- What the feature does.
- Why it would be useful.
- How it could fit into AgentHat.
- Whether it requires additional dependencies or system permissions.

Large architectural changes should be discussed before implementation.

## 6. Pull Request Guidelines

Before submitting a pull request:

- Make sure your changes are focused and complete.
- Test the affected functionality.
- Fix relevant linting, formatting, and build errors.
- Update documentation when necessary.
- Remove temporary files and debugging code.
- Ensure no secrets or private information are included.

### Pull Request Process

1. Commit your changes with a clear message.
2. Push your branch to your fork.
3. Open a pull request against the main repository.
4. Describe what changed and why.
5. Reference related issues when applicable.
6. Respond to review feedback.

Keep pull requests focused. Smaller, well-documented contributions are easier to review and maintain.

## 7. Commit Message Guidelines

Use clear and descriptive commit messages.

Recommended prefixes:

- `feat:` New feature
- `fix:` Bug fix
- `docs:` Documentation changes
- `refactor:` Code restructuring
- `perf:` Performance improvement
- `test:` Test-related changes
- `style:` Formatting or visual changes
- `chore:` Maintenance tasks

Examples:

- `feat: add support for additional AI providers`
- `fix: resolve application startup issue`
- `docs: improve installation instructions`
- `refactor: simplify provider configuration`

## 8. Testing

Contributors should run the relevant tests before submitting changes.

Where applicable, verify:

- The application starts successfully.
- Existing functionality continues to work.
- New functionality behaves as expected.
- Error handling works correctly.
- Frontend builds successfully.
- Automated tests pass.

Include relevant test results in your pull request description.

## 9. Code of Conduct

All contributors are expected to:

- Be respectful and professional.
- Welcome different perspectives.
- Provide constructive feedback.
- Avoid harassment, discrimination, or personal attacks.
- Focus discussions on improving the project.

Unacceptable behavior will not be tolerated.

## 10. License

By contributing to AgentHat, you agree that your contributions will be distributed under the project's existing license.

Make sure you have the right to submit any code, assets, or documentation you contribute.

## 11. Final Notes

AgentHat is an evolving project. Not every proposed feature or pull request will necessarily be accepted.

Maintainers may request changes, additional testing, or clarification before merging contributions.

Thank you for helping make AgentHat better!

**Built for curiosity. Developed for exploration.**
