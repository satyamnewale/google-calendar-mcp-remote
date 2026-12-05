# Google Calendar MCP Server

A remote **Google Calendar Model Context Protocol (MCP) Server** that enables AI assistants, autonomous agents, and applications to interact with Google Calendar through structured tools.

Built using Python 3.13, FastMCP, Google Calendar API, and Google OAuth 2.0, the server supports event management, calendar search, availability checking, scheduling, recurring events, and calendar summaries.

The server supports local execution through STDIO and remote access through Streamable HTTP.

For remote deployments, it uses Google OAuth 2.0 for user authorization, Supabase PostgreSQL for persistent OAuth storage, and encrypted token storage to support multiple users without sharing Google credentials.

Connect it to Claude Desktop, OpenAI Codex, or your own MCP-compatible AI agent.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Available MCP Tools](#available-mcp-tools)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Google Cloud Configuration](#google-cloud-configuration)
- [Authentication and OAuth](#authentication-and-oauth)
- [Configuration and Environment Variables](#configuration-and-environment-variables)
- [Integration Guide](#integration-guide)
  - [1. Clone and Run Your Own Instance](#1-clone-and-run-your-own-instance)
  - [2. Claude Desktop Integration](#2-claude-desktop-integration)
  - [3. OpenAI Codex Integration](#3-openai-codex-integration)
  - [4. Custom AI Agent Integration](#4-custom-ai-agent-integration)
- [Remote Deployment](#remote-deployment)
- [Local STDIO vs Remote HTTP](#local-stdio-vs-remote-http)
- [Read and Write Operations](#read-and-write-operations)
- [Usage Examples](#usage-examples)
- [Testing](#testing)
- [Continuous Integration](#continuous-integration)
- [Error Handling](#error-handling)
- [Security](#security)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

Managing calendars through natural-language interfaces requires accurate event retrieval, time calculations, availability checking, and reliable event modification.

This MCP server provides a structured interface between AI assistants and Google Calendar.

Instead of directly implementing Google Calendar API operations inside every AI application, developers can connect to this MCP server and reuse its tools.

### Supported Operations

- Create calendar events.
- Edit existing events.
- Delete events with explicit confirmation.
- Retrieve event details.
- Search events by date range and title.
- Find events with similar titles.
- Check calendar availability.
- Suggest available time slots.
- Create recurring events.
- Postpone scheduled events.
- Retrieve daily, weekly, and monthly calendar summaries.
- Retrieve available Google Calendars.

### Design Principles

- **Reusable:** One MCP server can be integrated into multiple applications.
- **Multi-user OAuth:** Remote users authorize their own Google accounts.
- **Secure Token Storage:** OAuth credentials are encrypted before persistent storage.
- **Stateless Request Processing:** User authorization is managed separately from individual tool calls.
- **Modular Architecture:** Authentication, storage, services, utilities, and MCP tools are separated.
- **Validated Operations:** Event inputs and scheduling parameters are validated before execution.

## Features

### 1. Event Management

Create and manage Google Calendar events.

Supported operations:

- Create timed events.
- Create all-day events.
- Create multi-day events.
- Edit event details.
- Retrieve individual events.
- Delete events.
- Postpone events.

Events can include:

- Title.
- Description.
- Location.
- Start and end times.
- Timezone.
- Reminders.
- Recurrence information.

### 2. Event Search

- Search events within a specified date range.
- Filter events by full or partial title.
- Retrieve event information chronologically.
- Find events with similar titles.
- Retrieve individual events using their event IDs.

Similar-event search uses string similarity rather than semantic embedding-based retrieval.

### 3. Calendar Availability

- Check whether a specified date-time interval is free.
- Retrieve busy intervals.
- Identify scheduling conflicts.
- Find alternative time slots.
- Configure meeting durations.
- Configure slot intervals.
- Set daily working hours.
- Exclude weekends.
- Limit the number of suggested slots.

### 4. Recurring Events

Create recurring events with configurable:

- Daily recurrence.
- Weekly recurrence.
- Monthly recurrence.
- Yearly recurrence.
- Recurrence intervals.
- Selected weekdays.

### 5. Event Postponement

Reschedule existing events while preserving other event properties.

### 6. Calendar Overview

Generate:

- Daily calendar summaries.
- Weekly calendar summaries.
- Monthly calendar summaries.
- Event counts.
- Grouped calendar information.

### 7. Google OAuth Authentication

- Google OAuth 2.0 integration.
- User authorization for remote access.
- Token refresh support.
- Persistent token storage.
- Encrypted OAuth token persistence.
- User-specific authorization records.

### 8. Reliability

- Pydantic event schemas.
- Date-time validation.
- Centralized exception handling.
- Unit testing.
- Service testing.
- Integration testing.
- OAuth testing.
- Storage testing.
- GitHub Actions CI.

## Architecture

The project separates MCP tool execution, calendar business logic, Google authentication, and persistent token storage.

### High-Level Architecture

```text
                  MCP CLIENT / AI AGENT
                            |
                            |
                      MCP Requests
                            |
                            v
                   +----------------+
                   |    FastMCP     |
                   |     Server     |
                   |   server.py    |
                   +----------------+
                            |
                            v
                     MCP Tool Layer
                            |
             +--------------+--------------+
             |              |              |
             v              v              v
        Event Tools    Search Tools   Availability Tools
             |              |              |
             +--------------+--------------+
                            |
                            v
                     Service Layer
                            |
                            v
                   Google Calendar API
                            |
                            v
                      Google Account


                 AUTHENTICATION LAYER
                 --------------------

                   Google OAuth 2.0
                           |
                           v
                    OAuth Provider
                           |
                           v
                 User Authorization
                           |
                           v
                 Token Management
                           |
                           v
                    Token Storage
                           |
                           v
                  Supabase PostgreSQL
                           |
                           v
                  Encrypted OAuth Tokens
```

### Remote OAuth Flow

```text
       MCP CLIENT
            |
            | Connect to remote MCP
            v
      FASTMCP SERVER
            |
            | Authentication required
            v
      GOOGLE OAUTH FLOW
            |
            v
      GOOGLE AUTHORIZATION
            |
            | User approves access
            v
      GOOGLE CALLBACK
            |
            v
      TOKEN MANAGEMENT
            |
            v
      TOKEN ENCRYPTION
            |
            v
      SUPABASE STORAGE
            |
            v
      AUTHENTICATED MCP SESSION
            |
            v
      CALENDAR TOOL OPERATIONS
```

The OAuth authorization flow and token storage are separate from the calendar service layer.

The OAuth provider handles authorization, while the storage layer persists user-specific encrypted token information.

## Available MCP Tools

The server documents 11 primary calendar tools.

| No. | Tool | Description |
|---|---|---|
| 1 | `create_calendar_event` | Create timed, all-day, multi-day, or recurring calendar events |
| 2 | `edit_calendar_event` | Modify an existing calendar event |
| 3 | `remove_calendar_event` | Delete an event after explicit confirmation |
| 4 | `get_calendar_event` | Retrieve details of an individual event |
| 5 | `postpone_calendar_event` | Reschedule an existing calendar event |
| 6 | `find_calendar_events` | Search events within a specified date range |
| 7 | `find_similar_calendar_events` | Find events using approximate title matching |
| 8 | `get_calendar_overview` | Generate daily, weekly, and monthly summaries |
| 9 | `check_calendar_availability` | Check calendar availability and conflicts |
| 10 | `suggest_available_slots` | Suggest available meeting slots |
| 11 | `get_calendar_list` | Retrieve calendars available to the authenticated account |

The current source also defines a diagnostic `test_google_timezone` MCP tool. It is not counted among the 11 primary user-facing tools.

### Event Creation

`create_calendar_event` supports timed, all-day, multi-day, and recurring events.

### Event Deletion

`remove_calendar_event` requires explicit confirmation.

The agent must obtain confirmation before calling the tool with the required confirmation argument.

Recurring-event deletion also requires an explicit deletion scope.

### Availability Checking

`suggest_available_slots` searches for available meeting intervals based on requested boundaries, duration, slot interval, working hours, and weekend preferences.

Availability suggestions are not reservations. The agent should recheck availability before creating the event.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.13 | Core implementation |
| FastMCP | MCP server and transport |
| Model Context Protocol | Communication with AI clients |
| Google Calendar API | Calendar event operations |
| Google OAuth 2.0 | User authorization |
| Supabase PostgreSQL | Persistent OAuth storage |
| Fernet encryption | OAuth token encryption |
| Pydantic | Event schema validation |
| `uv` | Dependency management |
| Pytest | Automated testing |
| GitHub Actions | Continuous integration |
| FastMCP Cloud | Remote application deployment |

## Project Structure

```text
google-calendar-mcp-remote/
│
├── .github/
│   └── workflows/
│       └── ci.yml
│
├── auth/
│   ├── google_auth.py
│   └── oauth_provider.py
│
├── config/
│   └── settings.py
│
├── errors/
│   ├── error_handler.py
│   └── exceptions.py
│
├── schemas/
│   └── event_schema.py
│
├── services/
│   ├── availability_service.py
│   ├── calendar_service.py
│   ├── calendar_summary.py
│   ├── event_search.py
│   ├── event_service.py
│   └── timezone_service.py
│
├── storage/
│   └── oauth_storage.py
│
├── tests/
│   ├── auth_tests/
│   ├── integration/
│   ├── services/
│   ├── storage_tests/
│   ├── unit/
│   ├── conftest.py
│   └── test_server_tools.py
│
├── utils/
│   ├── datetime_utils.py
│   ├── recurrence_utils.py
│   ├── timezone_context.py
│   └── validators.py
│
├── .env.example
├── .gitignore
├── .python-version
├── pyproject.toml
├── server.py
├── uv.lock
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.13 or newer.
- Git.
- [uv](https://docs.astral.sh/uv/).
- Google account.
- Google Cloud project.
- Google Calendar API enabled.
- Google OAuth credentials.
- Supabase project and PostgreSQL database for a remote deployment.

### Install uv

Windows:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

macOS / Linux:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Verify:

```bash
uv --version
```

### 1. Clone the Repository

```bash
git clone https://github.com/satyamnewale/google-calendar-mcp-remote.git

cd google-calendar-mcp-remote
```

### 2. Create a Virtual Environment

```bash
uv venv
```

Activate on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Activate on macOS / Linux:

```bash
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
uv sync
```

---

# Google Cloud Configuration

A Google Cloud project is required to access the Google Calendar API.

For local deployments, users can configure their own OAuth credentials.

For remote deployments, the application owner configures the OAuth client used by the deployed authorization provider.

## Step 1: Create a Google Cloud Project

1. Open [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project or select an existing project.
3. Open **APIs & Services**.
4. Navigate to **Library**.
5. Search for **Google Calendar API**.
6. Enable the API.

Official API documentation:

https://developers.google.com/workspace/calendar/api/guides/overview

## Step 2: Configure Google Auth Platform

1. Open Google Auth Platform.
2. Configure the application name.
3. Provide the required support email.
4. Configure the application audience.
5. Configure developer contact information.
6. Configure the required OAuth scopes.
7. Save the configuration.

If the application is in Testing mode, add the Google accounts that need authorization as test users.

**Important:** Google OAuth testing applications have publishing and test-user restrictions. A developer should review Google's current verification and token policies before operating a public multi-user deployment.

Documentation:

https://developers.google.com/identity/protocols/oauth2

## Step 3: Configure OAuth Scopes

The server needs the appropriate Google Calendar permissions.

Use the minimum permissions necessary for the operations you intend to support.

The scopes must match the implementation's actual OAuth configuration.

For example, Google Calendar scopes include:

| Scope | Purpose |
|---|---|
| `https://www.googleapis.com/auth/calendar.readonly` | Read calendar information |
| `https://www.googleapis.com/auth/calendar.events` | Manage calendar events |
| `https://www.googleapis.com/auth/calendar.calendarlist.readonly` | Read calendar-list information |

The exact scopes requested by the deployed application should be verified in its OAuth implementation and consent configuration.

Official reference:

https://developers.google.com/workspace/calendar/api/auth

## Step 4: Create OAuth Client Credentials

1. Navigate to Google Auth Platform.
2. Open Clients.
3. Create an OAuth client.
4. Choose the appropriate application type for the authorization flow configured by the application.
5. Configure the authorized redirect URI where applicable.
6. Create the OAuth client.
7. Download the client credentials.

For remote deployment, the redirect URI must match the actual callback URI used by the deployed OAuth provider.

Do not assume that a local redirect URI such as `http://localhost` is suitable for a remote deployment.

## Step 5: Protect Google Credentials

Never commit the following files to GitHub:

```text
credentials.json
token.json
client_secret.json
.env
```

Keep OAuth client secrets in the deployment's secret-management configuration.

Each deployment operator should manage their own Google Cloud project and OAuth client.

---

# Authentication and OAuth

The application supports different authentication configurations depending on how it is deployed.

## 1. Local Authentication

When a user clones and runs their own instance, Google authentication is configured for that user's environment.

The local authentication module uses:

- Google OAuth client credentials.
- Google Calendar API.
- Local authentication state managed by the implementation.

The user configures their credentials and authorizes their own Google account.

Local authentication is independent of the deployed multi-user OAuth storage.

## 2. Remote Authentication

The hosted deployment uses a remote OAuth architecture.

The general sequence is:

1. The MCP client initiates a connection.
2. The client handles the authentication challenge.
3. The user is redirected through the Google authorization process.
4. The user chooses a Google account.
5. The user approves the requested permissions.
6. Google returns the authorization result through the configured callback.
7. OAuth tokens are obtained and managed by the application.
8. Sensitive token values are encrypted.
9. Encrypted token data is stored in Supabase.
10. The user's authorized Google Calendar operations become available through the MCP connection.

## 3. Multi-User Token Storage

The remote deployment uses Supabase PostgreSQL as persistent storage.

The OAuth storage layer is responsible for persisting user-specific token information.

Conceptually:

```text
       USER A                       USER B
          |                            |
          v                            v
     GOOGLE OAUTH                GOOGLE OAUTH
          |                            |
          v                            v
     USER A TOKEN                USER B TOKEN
          |                            |
          v                            v
      ENCRYPTION                  ENCRYPTION
          |                            |
          +-------------+--------------+
                        |
                        v
                 SUPABASE DATABASE
                        |
                        v
                ENCRYPTED RECORDS
```

Tokens are encrypted using Fernet before storage.

The OAuth encryption key must remain private and must be consistent across application instances that need to decrypt the same stored records.

The storage layer should never store raw OAuth secrets as plaintext.

## 4. Token Refresh

Google OAuth tokens may expire.

The application must use the refresh-token mechanism implemented by the authentication provider to obtain renewed access tokens where permitted.

A successful authorization does not mean access tokens will remain valid indefinitely.

Refresh tokens may also become invalid due to revocation, expiration policies, or account/security changes.

Users may need to authorize the application again in those situations.

---

# Configuration and Environment Variables

The remote deployment requires configuration through environment variables.

The following variables are used in the deployment design:

| Variable | Purpose |
|---|---|
| `SUPABASE_DB_URL` | Supabase PostgreSQL connection string |
| `OAUTH_ENCRYPTION_KEY` | Fernet encryption key for OAuth token persistence |
| `FAST​​MCP_JWT_SIGNING_KEY` | FastMCP JWT signing configuration |

### Example `.env`

```env
SUPABASE_DB_URL=your_supabase_postgresql_connection_string

OAUTH_ENCRYPTION_KEY=your_fernet_encryption_key

FASTMCP_JWT_SIGNING_KEY=your_fastmcp_jwt_signing_key
```

Replace all placeholder values with your actual deployment credentials.

The example is a deployment configuration template, not a source of working credentials.

### Environment Variable Responsibilities

**SUPABASE_DB_URL**

Connects the application to Supabase PostgreSQL.

Use the connection string appropriate for the runtime and network environment.

**OAUTH_ENCRYPTION_KEY**

Used to encrypt and decrypt stored OAuth token material.

Generate a valid Fernet key using:

```bash
uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

The generated value must be preserved securely.

Never generate a new encryption key on every server startup.

Replacing the encryption key without migrating existing records can make previously stored tokens unreadable.

**FASTMCP_JWT_SIGNING_KEY**

Used for JWT signing configuration in the FastMCP authentication infrastructure.

Generate and configure this using the supported FastMCP authentication/deployment configuration. Treat it as a secret.

The three deployment secrets must be configured in the FastMCP Cloud environment rather than committed to the repository.

---

# Integration Guide

The server supports four main integration approaches.

| Integration | Execution | Authentication |
|---|---|---|
| Clone and run yourself | Local STDIO | Your own Google OAuth setup |
| Claude Desktop | Local or remote | Local OAuth or remote OAuth |
| OpenAI Codex | Local STDIO or remote HTTP | Local OAuth or remote OAuth |
| Custom agent | STDIO or Streamable HTTP | Based on selected deployment |

## 1. Clone and Run Your Own Instance

Use this method when you want complete control over the application, OAuth configuration, and source code.

### Step 1: Clone the Repository

```bash
git clone https://github.com/satyamnewale/google-calendar-mcp-remote.git

cd google-calendar-mcp-remote
```

### Step 2: Install Dependencies

```bash
uv sync
```

### Step 3: Configure Google Credentials

Create your Google OAuth application as described in the Google Cloud Configuration section.

Configure the credentials according to the authentication implementation.

The local authentication module expects the appropriate OAuth client configuration in the project environment.

Keep sensitive credentials outside version control.

### Step 4: Configure Local Environment

Copy the environment template:

Windows:

```powershell
Copy-Item .env.example .env
```

macOS / Linux:

```bash
cp .env.example .env
```

Inspect the configuration before starting the application.

Remote database and token-storage variables are required for the remote persistence setup; do not assume that the local STDIO execution automatically needs the deployed Supabase credentials.

### Step 5: Start the Local MCP Server

```bash
uv run fastmcp run server.py --transport stdio
```

The MCP server will communicate with the client over STDIO.

**Important:** The local OAuth configuration is specific to your installation. You must not use another person's client secrets or token files.

## 2. Claude Desktop Integration

Claude Desktop can connect to the local server through STDIO. Remote integration depends on the supported remote MCP configuration and OAuth flow of the installed Claude client version.

### Prerequisites

- [Claude Desktop](https://claude.ai/download)
- Python 3.13+
- uv
- Google Cloud OAuth configuration for a local deployment, or access to the hosted OAuth provider for a remote deployment

### Option A: Local STDIO Connection

#### Step 1: Install Claude Desktop

https://claude.ai/download

#### Step 2: Locate the Configuration File

Windows:

```text
%APPDATA%\Claude\claude_desktop_config.json
```

macOS:

```text
~/Library/Application Support/Claude/claude_desktop_config.json
```

#### Step 3: Configure the MCP Server

```json
{
  "mcpServers": {
    "google-calendar": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "C:\\PATH\\TO\\google-calendar-mcp-remote",
        "fastmcp",
        "run",
        "server.py",
        "--transport",
        "stdio"
      ]
    }
  }
}
```

Replace the local path with your actual project directory.

If `uv` cannot be found, use the absolute path to the executable:

```json
"command": "C:\\Users\\YOUR_USER\\.local\\bin\\uv.exe"
```

#### Step 4: Restart Claude Desktop

Restart Claude Desktop so it can load the configuration.

The Calendar MCP server should appear in the available integrations.

#### Step 5: Test

Try:

```text
Show my calendar for today.
```

```text
Find all meetings next week.
```

```text
Check whether I am free tomorrow at 4 PM.
```

Claude should discover the tools and use them to retrieve the required information.

### Option B: Remote HTTP Connection

For the hosted deployment, use:

```text
https://google-calendar-mcp-remote.fastmcp.app/mcp
```

Configure the remote MCP server through the remote MCP integration settings supported by your Claude Desktop release.

The client must be able to handle the server's OAuth authorization challenge and redirect the user through the configured authorization flow.

Do not manually paste Google access tokens into Claude configuration.

The user should complete OAuth authorization through the supported login process.

Official Anthropic documentation:

https://docs.anthropic.com/en/docs/claude-code/mcp

https://modelcontextprotocol.io/docs/develop/connect-remote-servers

## 3. OpenAI Codex Integration

Codex supports MCP servers using local STDIO and remote HTTP connections.

### Prerequisites

- [OpenAI Codex CLI](https://developers.openai.com/codex/cli/)
- A configured Codex account
- uv for local execution

### Step 1: Install Codex CLI

Follow the official guide:

https://developers.openai.com/codex/cli/

Verify:

```bash
codex --version
```

### Option A: Local STDIO Integration

Register the cloned Calendar MCP server.

PowerShell:

```powershell
codex mcp add google-calendar -- uv run --directory "C:\PATH\TO\google-calendar-mcp-remote" fastmcp run server.py --transport stdio
```

When necessary, specify the full path to `uv.exe`:

```powershell
codex mcp add google-calendar -- "C:\Users\YOUR_USER\.local\bin\uv.exe" run --directory "C:\PATH\TO\google-calendar-mcp-remote" fastmcp run server.py --transport stdio
```

### Option B: Remote HTTP Integration

You can connect directly to the hosted service without cloning the repository.

```bash
codex mcp add google-calendar --url https://google-calendar-mcp-remote.fastmcp.app/mcp
```

Codex registers the remote endpoint and handles the authentication interaction supported by its MCP client.

### Step 2: Verify the Connection

```bash
codex mcp list
```

Inspect the configuration:

```bash
codex mcp get google-calendar
```

### Step 3: Start Codex

```bash
codex
```

Try:

```text
Show my calendar for today.
```

```text
Find three available one-hour meeting slots next week.
```

```text
Create a meeting called Project Review on Monday at 11 AM.
```

For destructive operations such as deleting an event, the user must explicitly confirm the deletion.

Official Codex MCP documentation:

https://developers.openai.com/codex/mcp/

## 4. Custom AI Agent Integration

You can connect the Google Calendar MCP server to your own agent, application, or multi-agent system.

The server can be used with the official Python MCP SDK or an MCP-compatible framework.

### Option A: Connect to the Remote Server

Use this method when your AI application is deployed separately from the Calendar MCP server.

Endpoint:

```text
https://google-calendar-mcp-remote.fastmcp.app/mcp
```

Install the SDK:

```bash
uv add "mcp[cli]"
```

### Basic Remote MCP Client

```python
import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


MCP_URL = (
    "https://google-calendar-mcp-remote.fastmcp.app/mcp"
)


async def main():

    async with streamablehttp_client(MCP_URL) as (
        read_stream,
        write_stream,
        _,
    ):

        async with ClientSession(
            read_stream,
            write_stream,
        ) as session:

            await session.initialize()

            # Discover tools
            response = await session.list_tools()

            for tool in response.tools:
                print(tool.name, tool.description)

            # Example: list calendars
            result = await session.call_tool(
                "get_calendar_list",
                {},
            )

            print(result.content)


if __name__ == "__main__":
    asyncio.run(main())
```

**Authentication note:** The example above demonstrates the MCP session and tool-call layer. It does not implement the remote OAuth browser authorization flow by itself.

For the protected remote deployment, the client must complete the FastMCP OAuth flow and attach the resulting authorized access credentials to its MCP connection. Use a supported OAuth-capable MCP client or implement the required OAuth authorization and token lifecycle according to the server's authentication configuration.

Do not assume that an unauthenticated `streamablehttp_client` connection can execute protected calendar tools.

### Option B: Local STDIO Client

For local development, your application can launch the Calendar server as a subprocess.

```python
import asyncio

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():

    params = StdioServerParameters(
        command="uv",
        args=[
            "run",
            "--directory",
            "/absolute/path/to/google-calendar-mcp-remote",
            "fastmcp",
            "run",
            "server.py",
            "--transport",
            "stdio",
        ],
    )

    async with stdio_client(params) as (
        read_stream,
        write_stream,
    ):

        async with ClientSession(
            read_stream,
            write_stream,
        ) as session:

            await session.initialize()

            tools = await session.list_tools()

            for tool in tools.tools:
                print(tool.name)

            result = await session.call_tool(
                "get_calendar_list",
                {},
            )

            print(result.content)


if __name__ == "__main__":
    asyncio.run(main())
```

Replace the example project path with your actual location.

The local instance must have its own working Google OAuth configuration.

### Option C: Agent Workflow Integration

A custom AI agent can use the Calendar MCP server as a tool provider.

Example architecture:

```text
               USER REQUEST
                    |
                    v
                AI AGENT
                    |
                    v
              INTENT ANALYSIS
                    |
                    v
              MCP CLIENT LAYER
                    |
                    v
          GOOGLE CALENDAR MCP SERVER
                    |
           +--------+--------+
           |        |        |
           v        v        v
         Event   Search  Availability
         Tools   Tools     Tools
           |        |        |
           +--------+--------+
                    |
                    v
             GOOGLE CALENDAR
                    |
                    v
             STRUCTURED RESULT
                    |
                    v
                 AI AGENT
                    |
                    v
              USER RESPONSE
```

The agent decides which calendar operation is necessary.

The MCP server handles the actual Google Calendar operation.

The model should not be responsible for inventing event IDs, assuming availability, or claiming that a write operation succeeded before receiving the tool result.

---

# Remote Deployment

The project is deployed through **FastMCP Cloud**.

### Production MCP Endpoint

```text
https://google-calendar-mcp-remote.fastmcp.app/mcp
```

Transport:

```text
Streamable HTTP
```

### Deployment Components

| Component | Responsibility |
|---|---|
| FastMCP Cloud | Hosts the remote MCP application |
| FastMCP | Handles MCP communication and authentication integration |
| Google Cloud | Provides OAuth client credentials |
| Google OAuth | Handles user authorization |
| Google Calendar API | Provides calendar operations |
| Supabase | Persistent OAuth token storage |
| Fernet | Encrypts token material before storage |

### Deployment Architecture

```text
             MCP CLIENTS
                  |
                  v
           HTTPS / MCP
                  |
                  v
             FASTMCP CLOUD
                  |
          +-------+-------+
          |               |
          v               v
      AUTHENTICATION   MCP TOOLS
          |               |
          v               v
      GOOGLE OAUTH    CALENDAR SERVICES
          |               |
          v               v
      TOKEN STORAGE  GOOGLE CALENDAR API
          |
          v
      FERNET ENCRYPTION
          |
          v
        SUPABASE
```

## Deploy Your Own Instance

To deploy an independent instance:

1. Fork or clone the repository.
2. Create a FastMCP Cloud account.
3. Connect the repository.
4. Set the deployment entry point to `server.py`.
5. Configure the Python runtime.
6. Configure the required environment secrets.
7. Create/configure your Google OAuth client.
8. Register the correct authorization callback URI.
9. Configure the necessary Supabase database access.
10. Deploy and inspect the service logs.
11. Test OAuth authorization using a fresh MCP client.
12. Verify access-token refresh and persistent token retrieval.

Platform:

https://fastmcp.cloud/

## Supabase Configuration

A Supabase project is required for the remote persistent OAuth storage design.

### Step 1: Create a Supabase Project

https://supabase.com/

Create a new project and configure its database credentials.

### Step 2: Obtain the Database Connection String

Navigate to the project connection settings and obtain the PostgreSQL connection string.

Set:

```env
SUPABASE_DB_URL=your_database_connection_string
```

The runtime must be able to establish a PostgreSQL connection to the selected Supabase endpoint.

### Step 3: Configure Token Encryption

Generate a Fernet encryption key.

```bash
uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Configure:

```env
OAUTH_ENCRYPTION_KEY=your_generated_key
```

### Step 4: Configure FastMCP Cloud

Add the database URL and encryption key as deployment secrets.

Also configure the FastMCP signing key:

```env
FASTMCP_JWT_SIGNING_KEY=your_signing_key
```

Do not store production secrets in GitHub source files or expose them in logs.

---

# Local STDIO vs Remote HTTP

| Feature | Local STDIO | Remote HTTP |
|---|---|---|
| Server location | User's computer | FastMCP Cloud |
| Repository clone | Required | Not required |
| Python environment | Required locally | Managed by deployment |
| Google credentials | User's own credentials | Application owner's OAuth client |
| User authorization | Local OAuth setup | Remote OAuth flow |
| Token storage | Local authentication state | Supabase persistent storage |
| Token encryption | Depends on local configuration | Remote Fernet encryption |
| Database | Not inherently required | Required for hosted persistence |
| Multiple users | Separate local installations | Shared service with user-specific authorization |
| Maintenance | User managed | Deployment operator managed |
| Source customization | Full access | Client-side access only |

**Recommendation:** Choose local execution when you want complete control over the server. Choose the hosted deployment when you want to connect an existing compatible client without installing or managing the application.

---

# Read and Write Operations

The server provides both read and write capabilities.

Understanding the distinction is important when integrating it into an autonomous agent.

## Read Operations

Read operations retrieve information without modifying calendar data.

| Tool | Access Type |
|---|---|
| `get_calendar_event` | Read |
| `find_calendar_events` | Read |
| `find_similar_calendar_events` | Read |
| `get_calendar_overview` | Read |
| `check_calendar_availability` | Read |
| `suggest_available_slots` | Read |
| `get_calendar_list` | Read |

## Write Operations

Write operations modify Google Calendar data.

| Tool | Access Type |
|---|---|
| `create_calendar_event` | Write |
| `edit_calendar_event` | Write |
| `remove_calendar_event` | Delete |
| `postpone_calendar_event` | Write |

### Recommended Agent Behaviour

An agent should distinguish between information retrieval and calendar modification.

| User Request | Appropriate Operation |
|---|---|
| Show my meetings | Read |
| Check whether I am free | Read |
| Find available time slots | Read |
| Create a meeting | Write |
| Change a meeting time | Write |
| Delete a meeting | Destructive write |

### Deletion Confirmation

Event deletion requires explicit confirmation.

The agent should:

1. Identify the event.
2. Retrieve the event details.
3. Show the user which event will be deleted.
4. Obtain explicit confirmation.
5. Call the deletion tool with the confirmation argument.
6. Report the actual tool result.

Never treat a suggestion or an ambiguous statement as confirmation.

---

# Usage Examples

### 1. Retrieve Today's Calendar

User:

```text
Show my calendar for today.
```

Tool:

```text
get_calendar_overview
```

### 2. Search Events

User:

```text
Find all project meetings next week.
```

Tool:

```text
find_calendar_events
```

### 3. Check Availability

User:

```text
Am I free tomorrow between 3 PM and 5 PM?
```

Tool:

```text
check_calendar_availability
```

### 4. Suggest Meeting Slots

User:

```text
Find three available one-hour meeting slots next week,
excluding weekends.
```

Tool:

```text
suggest_available_slots
```

### 5. Create a Meeting

User:

```text
Create a meeting called Project Review on Monday
from 11 AM to 12 PM.
```

Tool:

```text
create_calendar_event
```

### 6. Postpone an Event

User:

```text
Move my project meeting to Friday from 2 PM to 3 PM.
```

Tool:

```text
postpone_calendar_event
```

### 7. Delete an Event

User:

```text
Delete my Project Review meeting.
```

The agent should identify the exact event and obtain explicit confirmation before calling:

```text
remove_calendar_event
```

---

# Testing

The project uses Pytest.

Install development dependencies:

```bash
uv sync --dev
```

### Run All Tests

```bash
uv run pytest
```

### Run Individual Test Categories

```bash
uv run pytest tests/unit
uv run pytest tests/services
uv run pytest tests/integration
uv run pytest tests/auth_tests
uv run pytest tests/storage_tests
```

### Run MCP Tool Tests

```bash
uv run pytest tests/test_server_tools.py -v
```

### Run with Detailed Output

```bash
uv run pytest -v
```

The test suite covers:

- Google OAuth authentication.
- OAuth provider behaviour.
- Token storage.
- Event schema validation.
- Calendar services.
- Availability services.
- Event search.
- Event creation.
- Event modification.
- Event deletion.
- Event postponement.
- MCP tool behaviour.
- Error handling.

---

# Continuous Integration

GitHub Actions is configured through:

```text
.github/workflows/ci.yml
```

The CI workflow automates dependency installation and testing.

It uses the repository's Python and dependency configuration and executes the test suite on the configured GitHub Actions triggers.

---

# Error Handling

The server provides centralized error handling.

Possible failures include:

| Error | Explanation |
|---|---|
| Authentication failure | Google authorization was unsuccessful |
| Expired access token | Token refresh is needed |
| Revoked refresh token | User needs to authorize again |
| Invalid event ID | The event cannot be retrieved |
| Invalid date-time | Input date or time is invalid |
| Scheduling conflict | Requested interval overlaps an existing commitment |
| Missing confirmation | Destructive operation needs explicit confirmation |
| Database connection error | Supabase is unavailable or improperly configured |
| Encryption failure | Token encryption or decryption failed |
| Google API error | Calendar API rejected the request |
| Invalid recurrence | Recurrence settings are invalid |

Errors should be handled by the consuming agent without falsely reporting that the intended calendar operation succeeded.

---

# Security

Security is especially important because the remote deployment provides access to personal calendar information.

### Google OAuth

- Users authorize their own Google accounts.
- Never share Google client secrets.
- Never commit OAuth credential files.
- Request only necessary OAuth permissions.
- Support reauthorization when access is revoked.

### Token Storage

- OAuth tokens are encrypted before persistent storage.
- Encryption keys are stored as deployment secrets.
- Database credentials are kept private.
- Do not log access tokens or refresh tokens.

### Calendar Operations

- Validate event IDs and scheduling parameters.
- Require explicit confirmation for deletion.
- Recheck availability before creating a meeting where conflicts matter.
- Do not expose one user's tokens or calendar records to another user.

### Deployment

- Keep environment variables outside source control.
- Protect the Supabase database.
- Use secure database connections.
- Protect signing and encryption keys.
- Review authorization and session-handling behaviour before production use.

**Important:** Encryption at rest does not automatically guarantee complete tenant isolation. The remote implementation must also correctly bind each MCP identity/session to its corresponding OAuth token record and enforce access control on every operation.

---

# Troubleshooting

### 1. MCP Server Does Not Connect

Check:

- The MCP endpoint.
- The transport configuration.
- Whether the deployment is running.
- Whether the client supports Streamable HTTP.
- Whether the client is handling authentication correctly.

### 2. Google Authorization Fails

Check:

- Google Calendar API is enabled.
- OAuth credentials are valid.
- The authorized redirect URI matches the deployment callback.
- Required OAuth scopes are configured.
- The account is an approved test user when required.

### 3. Token Refresh Fails

Check:

- The refresh token has not been revoked.
- The stored token record belongs to the correct user.
- The encryption key has not changed.
- Google OAuth client credentials are valid.
- The user has not exceeded or triggered Google's token revocation policies.

The user may need to authorize again.

### 4. Supabase Connection Fails

Check:

- Database connection string.
- Database credentials.
- Database network accessibility.
- Database connection limits.
- Deployment environment configuration.

### 5. Token Decryption Fails

Check:

- `OAUTH_ENCRYPTION_KEY` is correct.
- The key is the same as the one used to encrypt the stored token.
- The stored record is valid.
- The encryption key has not been accidentally regenerated.

Do not overwrite the original encryption key without planning a migration.

### 6. Calendar Events Are Not Found

Check:

- The correct Google account was authorized.
- The requested calendar is accessible.
- The date range is correct.
- The event belongs to the selected calendar.
- The requested timezone has been interpreted correctly.

---

# Contributing

Contributions, bug reports, improvements, and feature requests are welcome.

Suggested workflow:

1. Fork the repository.
2. Create a new feature branch.
3. Implement your changes.
4. Add or update tests.
5. Run the complete test suite.
6. Submit a pull request.

# License

Refer to the repository's license file for licensing information.

# Author

Developed by [Satyam Newale](https://github.com/satyamnewale).

Repository:

https://github.com/satyamnewale/google-calendar-mcp-remote

Production MCP endpoint:

https://google-calendar-mcp-remote.fastmcp.app/mcp