# Vidhya AI — Web Workspace

A premium React workspace for the Vidhya AI FastAPI backend. It covers the full
product surface: authentication, streaming chat, agents, knowledge bases,
long-term memory, usage analytics, administration, and preferences.

## Stack

| Concern     | Choice                                              |
| ----------- | --------------------------------------------------- |
| Runtime     | React 19 + TypeScript (strict, bundler resolution)  |
| Build       | Vite 6                                              |
| State       | Redux Toolkit + React Redux                         |
| Routing     | React Router 7 (data-free, declarative routes)      |
| Icons       | lucide-react                                        |
| Markdown    | react-markdown + remark-gfm                         |
| Styling     | Hand-written CSS with design tokens (no framework)   |

## Quick start

The backend must be running first. From the repository root:

```powershell
# Terminal 1 — backend on http://127.0.0.1:8000
cd backend
python run.py

# Terminal 2 — frontend on http://localhost:5173
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api`, `/health`, `/docs`, `/redoc`,
and `/openapi.json` to the backend, so the browser stays on a single origin and
no backend CORS changes are required.

> On Windows PowerShell, if `npm` is blocked by the execution policy, use
> `npm.cmd` instead.

## Scripts

| Script              | Purpose                                       |
| ------------------- | --------------------------------------------- |
| `npm run dev`       | Start the Vite dev server with API proxying   |
| `npm run typecheck` | Type-check the project without emitting files |
| `npm run build`     | Type-check and produce a production bundle    |
| `npm run preview`   | Serve the production build locally            |

## Environment variables

Copy `.env.example` to `.env` only if you need to override the defaults.

| Variable            | Default                 | Description                                                                 |
| ------------------- | ----------------------- | --------------------------------------------------------------------------- |
| `VITE_BACKEND_URL`  | `http://127.0.0.1:8000` | Proxy target used by the Vite dev and preview servers.                      |
| `VITE_API_BASE_URL` | `/api/v1`               | Direct API base for the browser. Leave unset to use the proxy.              |

If `VITE_API_BASE_URL` points at another origin, that backend must allow the
frontend origin via CORS.

## What's included

- **Auth** — register, login, silent access-token refresh, logout, logout-all,
  session expiry handling, and a bootstrapped `/auth/me` profile.
- **Chat** — conversation list with pin-free recents and archived toggle,
  create/rename/archive/delete, SSE token streaming with stop control, markdown
  rendering with GFM, citations, token usage, retry, and per-conversation agent,
  knowledge base, and model selection.
- **Agents** — CRUD agent builder with tool selection, public/active switches,
  a run playground, execution history, and trace steps.
- **Knowledge** — knowledge base CRUD, drag-and-drop document upload with
  progress, document status polling (pending/processing/ready/failed), reindex,
  and delete.
- **Memory** — long-term memory cards with importance scoring, create/edit/
  delete, and client-side search.
- **Usage** — range selector (7/30/90 days), request/token/latency stat cards,
  prompt-vs-completion split, and per-model distribution.
- **Admin** — user table with active/inactive toggles and audit log stream;
  non-admins see a locked panel.
- **Settings** — profile facts, workspace links, dark/light theme, security
  facts, and logout actions.
- **UX** — responsive layout with a mobile sidebar, keyboard-friendly modals,
  toast notifications, skeleton loaders, empty/error states, reduced-motion
  support, and persisted theme.

## Architecture

```
src/
  components/
    auth/        Route guards and auth shell pieces
    chat/        Thread, message bubble, composer, conversation settings
    layout/      Workspace shell, sidebar, topbar
    ui/          Buttons, inputs, modal, markdown, toasts, spinners
  lib/           API client, session storage, formatting helpers
  pages/         One component per route
  store/         Redux slices, store setup, typed hooks
  styles/        base, landing, workspace, chat, pages (imported by index.css)
  types.ts       API domain types mirrored from the backend schemas
```

### API client

`src/lib/api.ts` wraps `fetch` around the backend's response envelope:

```json
{ "success": true, "message": "...", "data": {}, "error": null, "request_id": "..." }
```

It attaches the bearer token, retries once after a 401 by rotating the refresh
token, broadcasts a `vidhya:session-expired` event when refresh fails, and
exposes an SSE helper for `/chat/conversations/{id}/messages/stream`.

List endpoints accept `page` / `page_size` (max 100); the UI currently requests
up to 100 items per collection and paginates in memory where it matters.

### State

| Slice           | Responsibility                                           |
| --------------- | -------------------------------------------------------- |
| `authSlice`     | Session bootstrap, login/register/logout, profile         |
| `chatSlice`     | Conversations, messages, streaming lifecycle              |
| `agentsSlice`   | Agents, tools, executions                                 |
| `knowledgeSlice`| Knowledge bases, documents, uploads, status polling       |
| `memorySlice`   | Memories and importance edits                             |
| `usageSlice`    | Usage summary by date range                               |
| `adminSlice`    | Users, status toggles, audit logs                         |
| `uiSlice`       | Toasts, theme, sidebar state                              |

The theme slice survives logout and session expiry so the user's preference is
not lost when the session ends.

## Backend contract notes

- Base path: `/api/v1`; health at `/health`.
- SSE events: `meta`, `token` (`delta`), `done` (`citations`, `usage`), `error`.
- Roles: `user`, `admin`. Admin routes live under `/admin`.
- Uploads are sent as multipart form data to `/documents/upload` with a
  `knowledge_base_id` query parameter.
