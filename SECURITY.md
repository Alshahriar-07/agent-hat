# Security Policy

Security is an important priority for AgentHat. We appreciate the efforts of security researchers and community members who help identify and responsibly report vulnerabilities.

This document explains how to report security issues and what to expect from the disclosure process.

## 1. Supported Versions

Security updates are generally prioritized for the latest stable release.

| Version | Security Support |
|---|---|
| Latest stable release | Supported |
| Previous releases | Best effort |
| Development builds | Not guaranteed |

Support status may change as the project evolves.

## 2. Reporting a Vulnerability

If you discover a potential security vulnerability in AgentHat, please report it privately.

**Do not publicly disclose the vulnerability before the maintainers have had a reasonable opportunity to investigate and address it.**

A useful report should include:

- A clear description of the vulnerability.
- The affected AgentHat version.
- The affected component or feature.
- The potential security impact.
- Steps to reproduce the issue in an authorized test environment.
- Relevant logs, screenshots, or proof-of-concept material.
- Any suggested mitigation, if available.

Avoid including real credentials, API keys, private user data, or other sensitive information.

### Where to Report

Use GitHub's private vulnerability reporting feature:

**Repository → Security → Advisories → Report a vulnerability**

If private vulnerability reporting is unavailable, contact the project maintainer through an established private communication channel.

Please do not use public GitHub issues for undisclosed security vulnerabilities.

## 3. Scope

Security reports related to the following areas are particularly relevant:

- Authentication and authorization.
- API key and credential storage.
- AI provider integrations.
- Local API and backend security.
- Tauri command permissions and frontend-to-backend communication.
- Unsafe system-level operations.
- Dependency vulnerabilities.
- Sensitive information exposure.
- Insecure file handling.
- Application update and installation security.
- Unauthorized access to local resources.

## 4. Responsible Disclosure

We ask security researchers to:

- Test only systems and environments they own or have explicit permission to assess.
- Avoid accessing, modifying, or deleting other people's data.
- Avoid disrupting services or application availability.
- Avoid social engineering, phishing, or physical attacks.
- Keep vulnerability details private until coordinated disclosure is agreed upon.
- Provide maintainers reasonable time to investigate and resolve reported issues.

AgentHat does not authorize testing against third-party systems without their permission.

## 5. What to Expect

After submitting a vulnerability report:

1. Maintainers will review the report.
2. Additional information may be requested.
3. The issue will be assessed for severity and impact.
4. A fix or mitigation may be developed.
5. A security update or advisory may be published when appropriate.

Response and resolution times depend on the severity, complexity, and available maintenance resources.

## 6. Security Best Practices for Contributors

All contributors should follow these requirements:

- Never commit API keys, passwords, tokens, or private credentials.
- Never hardcode secrets into source code.
- Use secure credential storage mechanisms.
- Validate untrusted inputs.
- Apply appropriate permission checks to sensitive operations.
- Avoid unnecessary system-level privileges.
- Keep dependencies reasonably up to date.
- Review third-party packages before introducing them.
- Never expose sensitive application data in logs.
- Avoid introducing unsafe command execution or file operations.

## 7. AI and Agent Security

Because AgentHat integrates AI providers and system-level capabilities, contributors should pay particular attention to:

- Prompt injection and untrusted AI-generated instructions.
- Unauthorized tool execution.
- Excessive agent permissions.
- Unsafe file and command operations.
- Leakage of API keys or conversation data.
- Improper handling of user approval and permission boundaries.

AI-generated output must not automatically be treated as trusted input for sensitive system operations.

Sensitive actions should use appropriate validation and authorization controls.

## 8. Security Updates

When a security issue is resolved, relevant fixes and advisories may be published through the project's GitHub repository and release notes.

Users are encouraged to keep their installations updated.

## 9. Recognition

We appreciate responsible security researchers who help improve AgentHat.

With the researcher's permission, maintainers may acknowledge their contribution in a security advisory or release notes.

## 10. Contact

For security-related concerns, use GitHub's private vulnerability reporting mechanism whenever available.

**Thank you for helping keep AgentHat secure.**
