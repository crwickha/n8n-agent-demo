# n8n AI Agent Demo — Meraki + MCP

AI-powered network operations agents built with [n8n](https://n8n.io), a custom Meraki MCP server, and LLMs. Four progressively complex agents that analyze, verify, and remediate Cisco Meraki network alerts with human-in-the-loop approval via Webex.

Full walkthrough: [Building AI Network Agents with n8n, MCP, and Cisco Meraki](https://blog.craigsandbacon.com)

## The 4 Agents

1. **Alert Analysis** — LLM analyzes a raw Meraki alert and posts a diagnosis to Webex.
2. **MCP-Verified Analysis** — LLM queries the Meraki dashboard via MCP to confirm the issue before responding.
3. **Single-Agent Remediation** — Diagnoses via MCP, sends a Webex Adaptive Card for human approval, then fixes the issue.
4. **Multi-Agent Pipeline** — Same approval flow, but remediation splits into three agents: verify, execute, confirm.

## Quick Start

```bash
git clone https://github.com/crwickha/n8n-agent-demo.git
cd n8n-agent-demo
cp .env.example .env
# Edit .env with your values
docker compose up -d
```

## Prerequisites

- Docker + Docker Compose
- Cloudflare account with a domain (for the tunnel)
- Cisco Meraki dashboard + API key
- Webex Bot token and room ID
- OpenAI and/or Anthropic API key

## Configuration

### Environment variables (.env)

| Variable | Description |
|---|---|
| `CLOUDFLARE_TUNNEL_TOKEN` | Token from your Cloudflare Tunnel |
| `MERAKI_API_KEY` | Meraki Dashboard API key |
| `MERAKI_ORG_ID` | Meraki organization ID (optional, auto-detected if you have one org) |

### After importing agents into n8n

Each agent workflow needs these values updated:

- **LLM credentials** — Re-link the OpenAI/Anthropic Chat Model nodes to your credentials
- **Webex Bot Bearer Token** — Replace `YOUR BOTS BEARER TOKEN` in every HTTP Request node
- **Webex Room ID** — Replace `YOUR ROOM ID` in every Webex node and the Prepare Response code node (Agents 3 and 4)

### Webex webhook (Agents 3 and 4)

Register a Webex webhook so card button clicks are sent back to n8n:

```bash
curl -X POST https://webexapis.com/v1/webhooks \
  -H "Authorization: Bearer YOUR_BOT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "n8n Card Response Handler",
    "targetUrl": "https://YOURDOMAIN/webhook/agent-demo",
    "resource": "attachmentActions",
    "event": "created"
  }'
```

### Meraki alert webhook

In the Meraki Dashboard, go to **Network-wide > Alerts** and add an HTTP server pointing to:

```
https://YOURDOMAIN/webhook/agent-demo
```

## Project Structure

```
.
+-- docker-compose.yml     # n8n + cloudflared + meraki-mcp
+-- .env.example           # Environment variable template
+-- meraki-mcp/
|   +-- Dockerfile
|   +-- meraki_mcp_server.py
+-- agents/
    +-- Agent1.json        # Alert Analysis (no MCP)
    +-- Agent2.json        # MCP-Verified Analysis
    +-- Agent3.json        # Single-Agent Remediation + Human Approval
    +-- Agent4.json        # Multi-Agent Pipeline
```

## Architecture

```
Meraki Dashboard --> Webhook --> n8n --> AI Agent(s) + MCP --> Meraki API
                                              |
                                              v
                                        Webex Teams
                                   (notifications + approvals)
```

The Meraki MCP server runs as an internal Docker container with no exposed ports. n8n connects to it at `http://meraki-mcp:3000/mcp` over the Docker bridge network.
