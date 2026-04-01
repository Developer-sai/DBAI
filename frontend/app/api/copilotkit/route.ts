/**
 * Next.js App Router API route – CopilotKit Runtime proxy.
 *
 * The browser's CopilotKit Provider sends requests here.
 * This route forwards them to the FastAPI /agui endpoint via HttpAgent.
 *
 * Architecture:
 *   Browser → POST /api/copilotkit → CopilotRuntime → HttpAgent → FastAPI /agui → LangGraph
 */
import { CopilotRuntime, copilotRuntimeNextJSAppRouterEndpoint } from "@copilotkit/runtime";
import { HttpAgent } from "@ag-ui/client";
import { NextRequest } from "next/server";

const DBAI_AGUI_URL = process.env.DBAI_AGUI_URL || "http://localhost:7089/agui";

const runtime = new CopilotRuntime({
  agents: {
    dbai: new HttpAgent({
      url: DBAI_AGUI_URL,
    }),
  },
});

export const POST = async (req: NextRequest) => {
  const { handleRequest } = copilotRuntimeNextJSAppRouterEndpoint({
    runtime,
    endpoint: "/api/copilotkit",
  });
  return handleRequest(req);
};
