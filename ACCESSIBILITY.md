# Accessibility

AgentHat aims to make its desktop experience accessible, understandable, and usable across different abilities, interaction methods, and system configurations.

Accessibility is an ongoing engineering consideration, not a feature limited to visual design.

This document defines accessibility principles and implementation expectations for contributors.

## 1. Accessibility Standards

AgentHat uses the following standards and guidelines as development references:

- **WCAG 2.2 AA** — Web Content Accessibility Guidelines.
- **WAI-ARIA** — Accessible Rich Internet Applications.
- **Windows Accessibility** — Platform-specific accessibility behavior.
- **Reduced Motion** — Respect for system motion preferences.

These references guide development. They do not imply that AgentHat is currently certified or fully compliant.

## 2. Keyboard Accessibility

Essential application functionality should be accessible without requiring a mouse.

Requirements:

- Interactive elements must support keyboard navigation.
- Maintain a predictable tab order.
- Provide visible focus indicators.
- Support appropriate Enter and Space interactions.
- Ensure dialogs and menus manage focus correctly.
- Prevent keyboard traps.
- Preserve logical focus when navigating between views.

Keyboard shortcuts should be consistent and documented.

## 3. Visual Accessibility

The interface should prioritize readability and visual clarity.

Guidelines:

- Maintain sufficient text and interface contrast.
- Avoid using color as the only indicator of state.
- Use readable typography and appropriate spacing.
- Ensure controls have distinguishable interactive states.
- Support Windows display scaling.
- Avoid unnecessary visual clutter.
- Ensure important information remains distinguishable in different interface states.

Where practical, target WCAG 2.2 AA contrast requirements:

- Normal text: 4.5:1.
- Large text: 3:1.
- Essential graphical controls and interface components: 3:1.

## 4. Screen Readers and Assistive Technologies

React components should expose meaningful semantic information to assistive technologies.

Development expectations:

- Prefer semantic HTML elements.
- Provide accessible names for interactive controls.
- Associate labels with form inputs.
- Use appropriate ARIA attributes when necessary.
- Provide meaningful alternative text for informative images.
- Mark decorative images appropriately.
- Ensure dialogs expose their accessible names and descriptions.
- Announce important dynamic status updates appropriately.

Avoid unnecessary ARIA attributes when native HTML semantics already provide the required accessibility.

## 5. Motion and Animation

AgentHat uses visual effects and animations as part of its workstation experience.

Animations must not prevent users from understanding or operating the interface.

Requirements:

- Respect the `prefers-reduced-motion` media query.
- Reduce or disable non-essential animations when requested.
- Avoid flashing or rapidly changing visual effects.
- Do not communicate critical information exclusively through animation.
- Keep transitions short and purposeful.
- Ensure animated elements do not interfere with keyboard focus.

Example:

```css
@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    scroll-behavior: auto !important;
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}
```

Use this as a starting point and verify that essential interaction feedback remains understandable.

## 6. Forms, Feedback, and Errors

Configuration screens, provider settings, and other forms should communicate information clearly.

Requirements:

- Every input must have an accessible label.
- Required fields must be identifiable.
- Validation messages must explain the problem.
- Errors must not rely exclusively on color.
- Preserve user input when validation fails where possible.
- Provide clear success, warning, and error feedback.
- Associate validation messages with their relevant inputs.

## 7. Desktop Accessibility

AgentHat is built with Tauri 2 and React, with Windows as its primary development target.

Contributors should consider:

- Windows display scaling.
- Keyboard and mouse interaction.
- WebView2 accessibility behavior.
- Native window focus management.
- Windows screen reader compatibility.
- System-level accessibility preferences.
- Consistent interaction behavior across application windows.

Native desktop functionality should remain understandable and predictable.

## 8. AI Agent Accessibility

AgentHat includes AI-assisted workflows, execution monitoring, and approval interactions.

Accessibility must extend to these workflows.

Guidelines:

- Clearly distinguish agent messages from system notifications.
- Display execution states using text and visual indicators.
- Make approval requests understandable.
- Ensure sensitive-action confirmations are keyboard accessible.
- Provide text alternatives for important audio-based information.
- Avoid relying exclusively on sound or animation for notifications.
- Keep execution logs readable and navigable.

Users should be able to understand what the agent is doing without depending on a single sensory channel.

## 9. Accessibility Testing

Contributors should consider accessibility during implementation and review.

Recommended checks:

| Area | Verification |
|---|---|
| Keyboard | Navigate essential workflows without a mouse |
| Focus | Verify visible and logical focus indicators |
| Contrast | Check text and interface contrast |
| Screen Readers | Test important controls and notifications |
| Motion | Verify reduced-motion behavior |
| Scaling | Check different Windows display scaling settings |
| Forms | Verify labels, validation, and error feedback |
| Dialogs | Verify focus handling and keyboard interaction |

Automated accessibility testing is encouraged, but it does not replace manual testing.

## 10. Reporting Accessibility Issues

If you encounter an accessibility issue, report it through GitHub Issues.

Include:

- A clear description of the issue.
- The affected screen or component.
- Steps to reproduce the problem.
- Operating system and relevant settings.
- Assistive technology information, when applicable.
- Screenshots or recordings, when useful.

Do not include passwords, API keys, or other sensitive information.

## 11. Contributing

Accessibility improvements are welcome.

Contributions may include:

- Keyboard navigation improvements.
- Better semantic HTML.
- Screen reader compatibility.
- Contrast and readability improvements.
- Reduced-motion support.
- Accessible forms and dialogs.
- Improved status and notification communication.

Please follow [CONTRIBUTING.md](CONTRIBUTING.md) before submitting changes.

## 12. Continuous Improvement

Accessibility is an ongoing responsibility throughout AgentHat's development.

These guidelines will evolve as the application gains new features, interaction patterns, and platform integrations.

**Our goal is to make powerful technology easier to understand and use, without unnecessary accessibility barriers.**
