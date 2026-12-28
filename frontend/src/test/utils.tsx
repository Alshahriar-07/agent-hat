import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router-dom";
import { ToastProvider } from "../components/Toast";
import { BackendProvider } from "../state/BackendContext";
import { ProjectsProvider } from "../state/ProjectsContext";

export function renderWithApp(ui: ReactElement, { initialPath = "/" }: { initialPath?: string } = {}) {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <BackendProvider>
        <ProjectsProvider>
          <ToastProvider>{ui}</ToastProvider>
        </ProjectsProvider>
      </BackendProvider>
    </MemoryRouter>,
  );
}

export function resetUiStorage() {
  try {
    window.localStorage.clear();
  } catch {
    // ignore
  }
}
