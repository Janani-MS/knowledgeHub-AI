# React + Vite

This template provides a minimal setup to get React working in Vite with HMR and some ESLint rules.

## Authentication setup

Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` in `frontend/.env`.
Use the Supabase publishable/anon key, never a service-role or secret key.
Enable the email provider in Supabase and configure its site URL and redirect
URLs for the frontend. When email confirmation is enabled, users must verify
their email before signing in.

Set `VITE_API_BASE_URL` to the FastAPI origin. The document API defaults to
`https://knowledgehub-ai-hzoy.onrender.com` when this variable is not set.

For password recovery, add each frontend origin (for example,
`http://localhost:5173` and the production origin) to Supabase Auth's allowed
redirect URLs. Recovery emails redirect to the current origin; configure the
project's email delivery settings for production.

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react) uses [Oxc](https://oxc.rs)
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react-swc) uses [SWC](https://swc.rs/)

## React Compiler

The React Compiler is not enabled on this template because of its impact on dev & build performances. To add it, see [this documentation](https://react.dev/learn/react-compiler/installation).

## Expanding the ESLint configuration

If you are developing a production application, we recommend using TypeScript with type-aware lint rules enabled. Check out the [TS template](https://github.com/vitejs/vite/tree/main/packages/create-vite/template-react-ts) for information on how to integrate TypeScript and [`typescript-eslint`](https://typescript-eslint.io) in your project.
