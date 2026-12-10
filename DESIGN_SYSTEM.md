# Bergscope visual system

## Product direction

Bergscope is a data observability and evidence product for Apache Iceberg teams. The interface should feel like a precise engineering instrument with a calm, high-end editorial shell: technical enough for platform teams, legible enough for auditors, and explicit about evidence limits.

## Tokens and decisions

- **Visual style:** restrained observability console with editorial marketing layouts, layered catalog diagrams, and quiet ambient lighting.
- **Palette:** ink/plum for analytical surfaces; warm white and pale lavender for page grounds; violet for brand actions; clear blue for architecture and navigation signals; green, amber, and red for verified, pending, and failed states.
- **Typography:** Space Grotesk for display headings, Inter Tight for interface and body copy, JetBrains Mono for IDs, fingerprints, and compact technical labels.
- **Spacing and shape:** 4/8/12/16/24/32/48/64 spacing rhythm; 8px controls, 12px compact panels, 18px feature surfaces; 1px borders and layered shadows create depth.
- **Dark mode:** no global dark mode. Dark surfaces are reserved for workflow diagrams and evidence-focused sections where contrast helps explain system boundaries.
- **Motion:** low intensity. Use short transitions for state changes, honor `prefers-reduced-motion`, and avoid animated background loops that compete with evidence.
- **Design variance:** 5/10. Expressive section composition, consistent navigation and controls.
- **Visual density:** 4/10 on marketing pages; 8/10 in workspace and report views.

## Component source policy

Use free component libraries as reviewed source code, not as a collection of unrelated visual systems. Motion for React is integrated for accessible solution switching; Lucide React and Simple Icons provide the existing icon language. Refer to `apps/web/UI_RESOURCES.md` for the reviewed source directory and license/accessibility notes. Keep core evidence presentation product-specific.
