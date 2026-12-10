# Bergscope design backup — 2026-12-10

This snapshot preserves the complete pre-component-registry web UI: App Router pages and styles, shared components, static public assets, package manifest, and TypeScript config.

To restore manually, copy `app`, `components`, and `public` back into `apps/web/`, then restore `package.json` and `tsconfig.json` if dependencies or compiler configuration were changed. This snapshot does not include `node_modules`, `.next`, or application data.
