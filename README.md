# Claude + OpenAI MCP tools

This remote MCP server gives Claude three tools:
- `generate_image`: generates an image through the OpenAI Images API and returns it as image content.
- `calculate`: safely evaluates arithmetic and common math functions.
- `solve_equation`: solves equations using SymPy.

## Costs and subscriptions

Claude Pro pays for Claude chat, not OpenAI API calls. OpenAI API image generation is billed separately. Math tools run on your server and do not require an OpenAI API call.

## Deploy to Render

1. Create a GitHub repository and upload these files.
2. In Render, create a new Web Service from that repository.
3. Render can use `render.yaml`; alternatively set:
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn server:app --host 0.0.0.0 --port $PORT`
4. In Render's Environment settings, add:
   - `OPENAI_API_KEY` = your OpenAI API key
   - `MCP_ACCESS_TOKEN` = a long random secret (at least 32 random characters)
   - `OPENAI_IMAGE_MODEL` = `gpt-image-2.5-flare`
5. Deploy. Your MCP endpoint is `https://YOUR-SERVICE.onrender.com/mcp`.
6. Keep the service awake if your host's free tier sleeps; first requests may otherwise take time.

Never put API keys in GitHub, this README, or the Android app.

## Connect Claude Pro

Use Claude web on Android Chrome for initial setup if the mobile app does not show all connector controls:

1. Open Claude's Connectors settings.
2. Choose **Add custom connector**.
3. Choose a remote/web MCP connector.
4. Enter `https://YOUR-SERVICE.onrender.com/mcp`.
5. For authentication choose API key / bearer token if offered.
6. Set the header to `Authorization` and the value to `Bearer YOUR_MCP_ACCESS_TOKEN` (if the UI asks for the full header value). If it offers a dedicated Bearer option, enter only the token.
7. Save and connect.
8. In a chat, use the `+` menu → Connectors and enable this connector.

Claude's exact connector setup screens can vary. If the connector setup does not allow a bearer header for a custom connector, do not remove server authentication; use an MCP host that supports Claude's OAuth flow or configure the supported authentication method.

## Try these prompts in Claude

- "Use the math tool to calculate (sqrt(81) + 5)^2 / 4."
- "Solve x**2 - 5*x + 6 = 0 for x."
- "Generate an image of a whimsical hand-painted seaside village at sunset."

## Android notes

You do not run Python on Android. Hosting runs remotely. Android is only used to open Claude and manage the connector. Claude's mobile connector feature may be beta; use claude.ai in Chrome for setup if needed.

## Security

- Treat the MCP server as a powerful private service.
- Keep the endpoint protected by the bearer token.
- Never share the token or OpenAI key.
- Rotate the token if exposed.
- Only connect your own server; inspect code before deploying.
- The math parser intentionally supports a limited set of expressions and functions.
