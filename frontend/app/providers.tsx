"use client";

import { CopilotKit } from "@copilotkit/react-core";

interface ProvidersProps {
  children: React.ReactNode;
}

export function Providers({ children }: ProvidersProps) {
  return (
    <CopilotKit
      runtimeUrl="/api/copilotkit"
      agent="dbai"
      showDevConsole={false}
    >
      {children}
    </CopilotKit>
  );
}
