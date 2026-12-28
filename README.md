<div align="center">

<img src="assets/banner.jpeg" alt="AgentHat Workstation" width="100%">

<br>

# AgentHat

### ◈ AI-Powered Cybersecurity Research Workstation

**Observe. Research. Understand.**

An AI-powered desktop environment for bug bounty hunters, security researchers, and developers.

<br>

[![Platform](https://img.shields.io/badge/Platform-Windows-0078D4?style=flat-square&logo=windows&logoColor=white)](https://github.com/Alshahriar-07/AgentHat)
[![Framework](https://img.shields.io/badge/Desktop-Tauri%202-FFC131?style=flat-square&logo=tauri&logoColor=black)](https://tauri.app/)
[![Frontend](https://img.shields.io/badge/Frontend-React-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev/)
[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Language](https://img.shields.io/badge/Language-Python-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Development](https://img.shields.io/badge/Status-Active%20Development-orange?style=flat-square)](https://github.com/Alshahriar-07/AgentHat)

<br>

[Features](#-features) · [Architecture](#-architecture) · [Installation](#-getting-started) · [Roadmap](#-roadmap) · [Contributing](#-contributing)

</div>

---

## ◈ Overview

Security research often requires switching between terminals, browsers, AI interfaces, testing tools, and documentation systems.

**AgentHat aims to bring these workflows together.**

It is a native desktop workstation designed to combine AI-assisted research, project management, tool integration, execution monitoring, and vulnerability analysis into one unified environment.

The vision is to evolve AgentHat into a capable autonomous security research agent that can plan investigations, coordinate tools, analyze results, validate findings, and produce structured reports.

> Built for authorized security research, bug bounty hunting, and ethical security testing.

---

## ✳ Features

### ◉ AI Agent Workspace

A dedicated environment for managing AI-assisted security research.

- Task planning and execution foundations.
- Research task management.
- Execution status monitoring.
- Activity and task history.
- Multiple AI provider configurations.

### ◈ AI Provider Management

Freedom to configure different AI models and providers.

- Multiple provider configurations.
- Save and manage provider settings.
- Model selection.
- Local and remote model integrations.

### ⌘ Research Environment

A unified environment for security research activities.

- Project-based workspace management.
- Integrated terminal.
- Browser workspace.
- Security tool management.
- Authorized scope management.

### ◷ Execution Visibility

Understand what the agent is doing.

- Agent activity monitoring.
- Tool execution history.
- Approval requests.
- Execution status and logs.
- Workspace activity tracking.

### ⬡ Findings & Evidence

Keep research results organized.

- Centralized findings management.
- Evidence organization.
- Severity and confidence tracking.
- Research report organization.

### ◈ Security & Control

Security and transparency are fundamental to AgentHat.

- Explicit authorization and scope management.
- Approval-based sensitive operations.
- Execution auditing.
- Secure provider credential handling.

*Feature availability depends on the current implementation. Planned capabilities are not represented as completed features.*

---

## ▣ Interface

AgentHat follows a dark, technical workstation design inspired by modern developer environments.

The interface emphasizes:

- Clear information hierarchy.
- Dense but readable layouts.
- Operational visibility.
- Efficient navigation.
- Context-aware workspace organization.

### Workstation Layout

| Workspace | Responsibility |
|:--|:--|
| ◉ Navigation & Tasks | Projects, tasks, and execution status |
| ◈ Agent Workspace | Agent activity, tool execution, and approvals |
| ⌘ Live Context | Browser information, files, and execution details |

---

## ⚙ Technology Stack

| Layer | Technology |
|:--|:--|
| Desktop Framework | Tauri 2 |
| Frontend | React |
| Language | TypeScript |
| Build Tool | Vite |
| Backend | Python |
| API Framework | FastAPI |
| Database | SQLite |
| Real-time Communication | Server-Sent Events |
| Desktop Runtime | WebView2 |

---

## ⬡ Architecture

AgentHat uses a native desktop architecture connecting a React frontend with a Python backend.

<div align="center">

```text
                 ┌──────────────────────┐
                 │     AgentHat         │
                 │    Desktop App       │
                 └──────────┬───────────┘
                            │
                 ┌──────────▼───────────┐
                 │      Tauri 2         │
                 │    Native Shell      │
                 └──────────┬───────────┘
                            │
                 ┌──────────▼───────────┐
                 │   React + TypeScript │
                 │     Frontend UI      │
                 └──────────┬───────────┘
                            │
                       API / SSE
                            │
                 ┌──────────▼───────────┐
                 │    FastAPI Backend   │
                 └──────────┬───────────┘
                            │
             ┌──────────────┼──────────────┐
             │              │              │
       ┌─────▼─────┐  ┌─────▼─────┐  ┌─────▼─────┐
       │ AI Agent  │  │   Tools   │  │ Database  │
       └─────┬─────┘  └─────┬─────┘  └─────┬─────┘
             │              │              │
        Providers      Execution         SQLite
             │         & Approval
             │
          AI Models
```

</div>

### Application Lifecycle

The Python launcher manages the backend and desktop application lifecycle.

Tauri provides the native desktop shell, while the React frontend communicates with the backend through the application's API and real-time event infrastructure.

---

## ⇩ Getting Started

### Prerequisites

For local development:

- Python
- Node.js and npm
- Rust toolchain
- Microsoft C++ Build Tools (Windows)
- Microsoft WebView2 Runtime

### 01 — Clone Repository

```bash
git clone https://github.com/Alshahriar-07/AgentHat.git

cd AgentHat
```

### 02 — Install Backend Dependencies

```bash
pip install -r requirements.txt
```

### 03 — Install Frontend Dependencies

```bash
cd frontend

npm install

cd ..
```

### 04 — Launch AgentHat

```bash
python -m agenthat
```

The Python launcher starts the backend and opens the native Tauri desktop window.

*Development instructions may evolve as the project develops.*

---

## ◫ Project Structure

```text
AgentHat/
│
├── agenthat/
│   └── backend/
│
├── frontend/
│   └── src/
│
├── tests/
│
├── assets/
│   └── banner.jpeg
│
├── PLAN/
│
├── release/
│   └── v1/
│
├── README.md
├── CONTRIBUTING.md
├── SECURITY.md
├── ACCESSIBILITY.md
├── CHANGELOG.md
├── PROJECT_BRAIN.md
└── TRACE.md
```

*High-level project structure. Individual modules may evolve.*

---

## ⛨ Security & Responsible Use

AgentHat is intended for:

- Authorized security research.
- Bug bounty hunting.
- Defensive security testing.
- Educational security analysis.

The project prioritizes:

| Principle | Description |
|:--|:--|
| Authorization | Explicit target authorization |
| Scope | Scope-aware research workflows |
| Control | Approval for sensitive operations |
| Transparency | Observable execution |
| Privacy | Secure credential handling |
| Accountability | Auditable operations |

Never use AgentHat to access, test, or interfere with systems without authorization.

See [SECURITY.md](SECURITY.md) for the security policy.

---

## ◷ Development Status

<div align="center">

### ACTIVE DEVELOPMENT

`Windows-first` · `Native Desktop` · `AI Integration`

</div>

AgentHat is actively evolving.

Current development priorities include:

- Improving agent architecture.
- Building reliable execution workflows.
- Expanding tool integration.
- Improving real-time execution visibility.
- Refining the workstation interface.
- Strengthening security and permission controls.
- Preparing stable Windows releases.

Not every planned capability is available in the current version.

---

## ⌁ Roadmap

### Foundation

- [x] Native Tauri desktop foundation
- [x] Python backend integration
- [x] Project and task foundations
- [x] AI provider configuration foundations
- [x] Terminal and browser foundations

### Agent & Execution

- [ ] Unified real-time execution event system
- [ ] Complete live tool output streaming
- [ ] Advanced agent activity monitoring
- [ ] Improved autonomous task execution
- [ ] Expanded tool integration
- [ ] Advanced findings validation

### Quality & Release

- [ ] Complete workstation UI
- [ ] Comprehensive integration testing
- [ ] Improved error handling and reliability
- [ ] Windows installer and release packaging

---

## ◈ Documentation

| Document | Description |
|:--|:--|
| [CONTRIBUTING.md](CONTRIBUTING.md) | Contribution guidelines |
| [SECURITY.md](SECURITY.md) | Security policy |
| [ACCESSIBILITY.md](ACCESSIBILITY.md) | Accessibility guidelines |
| [CHANGELOG.md](CHANGELOG.md) | Release history |
| [PROJECT_BRAIN.md](PROJECT_BRAIN.md) | Architecture and development context |
| [TRACE.md](TRACE.md) | Development records |

---

## ⌘ Contributing

Contributions, ideas, bug reports, and architectural discussions are welcome.

Whether you are interested in improving the interface, integrating AI providers, developing agent capabilities, or strengthening security, your contributions can help shape AgentHat.

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before submitting a contribution.

For discussions and feature proposals, use GitHub Discussions.

---

## ◈ License

License information will be published with the project's official release.

---

<div align="center">

## AgentHat

**Observe. Research. Understand.**

Built for curiosity. Developed for exploration.

<br>

**Created by [Al Shahriar Sowan](https://github.com/Alshahriar-07)**

<br>

[![GitHub](https://img.shields.io/badge/GitHub-Alshahriar--07-181717?style=flat-square&logo=github)](https://github.com/Alshahriar-07)
[![Repository](https://img.shields.io/badge/Repository-AgentHat-222222?style=flat-square&logo=github)](https://github.com/Alshahriar-07/AgentHat)

</div>
