# Bergscope component selections

Reviewed the open component libraries on 10 December 2026 and selected patterns for the actual storage recovery, lineage, and deletion proof workflows. The site uses their interaction ideas and accessible structure, while keeping Bergscope's data model, layout, wording, and identity original.

## Implementation status

These are reference patterns, not a promise to install every library or paste its demo unchanged. Several were already expressed in Bergscope's first-party components before this pass; the integration column describes the implementation in the app. This pass adds reduced-motion-aware staged reveals to the solution workflow path, spring feedback to the live calculator gauge, arrival transitions for real scan metrics and verifier results, and a clear selected state for lineage rows. The App Router favicon now uses the same outlined Bergscope B mark as the site wordmark.

The marketing shell, report evidence, and workspace remain purpose-built components. Their interactions are driven by actual user actions and API results; animations do not invent scan progress, customer activity, or evidence.

## Selected component map

| Bergscope surface | Selected reference | Why it fits | Integration |
| --- | --- | --- | --- |
| Landing and product hero | [21st.dev feature blocks](https://21st.dev/community/components) and [Magic UI animated grids](https://magicui.design/docs/components/animated-grid-pattern) | Product screenshots and clear evidence claims should lead; a low contrast grid and soft light help frame the instrument without distracting from it. | Existing first-party hero and screenshots remain primary; existing ambient grid/light styling is kept subtle. |
| Scan result metrics | [21st.dev Stats & KPIs](https://21st.dev/community/components/s/stat) | Three compact values communicate recoverable storage, monthly cost, and evidence coverage at a glance. | Existing report metric cards with restrained lift/focus states. |
| Object lineage and proof | [shadcn/ui Trace](https://ui.shadcn.com/docs/components/base/trace) | A trace is a natural model for metadata references, object versions, evidence checks, and expandable details. | Existing file lineage rows and selected-object chain preserve the real Iceberg edge data; report tabs now use a shared-motion selected indicator and short reduced-motion-aware content transition. |
| Recovery estimate | [Animata Gauge Chart](https://animata.design/docs/graphs/gauge-chart) and [Storage Status](https://animata.design/docs/widget/storage-status) | A bounded percentage plus storage amount turns the calculator's inputs into an interpretable visual estimate. | Accessible `meter` gauge updates from the real calculator state. |
| Scenario selection and scan status | [Animata Status Button](https://animata.design/docs/button/status-button), [Spinner](https://animata.design/docs/loading/spinner), and [Storage Status](https://animata.design/docs/widget/storage-status) | The user needs visible idle, scanning, success, and failure states for the three synthetic scenarios. | Existing scenario controls, scan button, status text, and report verdict remain tied to the API response. No decorative timer or fake progress is shown. |
| Product workflows / solution carousel | [Animata Fluid Tabs](https://animata.design/docs/navigation/fluid-tabs) and [Animated Timeline](https://animata.design/docs/list/animatedtimeline) | Tabs connect three distinct buyer jobs, while the diagram follows inputs through analysis to reviewable output. | Existing accessible solution controls and Motion transitions; each panel diagram represents its workflow. |
| Architecture section | [21st.dev Animated Features Bento](https://21st.dev/community/components) | A bento-like stack differentiates consumers, product API, upcoming layer, evidence engine, and registered sources. | Existing custom architecture stack; roadmap timing is explicitly uncommitted. |
| Sandbox and report tables | [shadcn/ui Data Table](https://ui.shadcn.com/docs/components/base/data-table), [Tabs](https://ui.shadcn.com/docs/components/base/tabs), and [Trace](https://ui.shadcn.com/docs/components/base/trace) | Dense evidence needs keyboard access, clear column hierarchy, filters, bounded rows, and a predictable way to switch findings, lineage, and proof. | Existing semantic table, filter, pagination-by-show-more, selectable lineage rows, and report fingerprint. |
| Workspaces and navigation | [shadcn/ui Sidebar](https://ui.shadcn.com/docs/components/base/sidebar), [Navigation Menu](https://ui.shadcn.com/docs/components/base/navigation-menu), and [Dropdown Menu](https://ui.shadcn.com/docs/components/base/dropdown-menu) | Workspace navigation and product mega-menu need focusable, understandable controls rather than novelty. | Existing first-party navigation and workspace rail. |
| Public trust, verifier, and calculator | [shadcn/ui Alert, Card, Field, Progress, and Dialog](https://ui.shadcn.com/docs/components) | These tools explain the check and its limits, expose validation errors, and show results without implying stronger proof than observed. | Existing custom cards, field labels, verifier states, and scope caveats. |
| Buttons and micro-interactions | [Animata Slide Arrow Button](https://animata.design/docs/button/slide-arrow-button), [Magic UI Shimmer Button](https://magicui.design/docs/components/shimmer-button), [Magic UI Shine Border](https://magicui.design/docs/components/shine-border) | Arrow motion and a small top highlight create the soft dimensional feedback in the reference without turning an enterprise console into a glowing toy. | Existing violet and outline button system; motion is limited to hover/press and honors reduced motion. |
| Ecosystem proof | [21st.dev Integration Grid](https://21st.dev/community/components) | Familiar ecosystem marks clarify the supported Iceberg, Avro, Spark, Flink, S3, and MinIO boundary. | Existing official/brand marks with names and attribution note; no client logos or implied customers. |

## Components deliberately left out

- Orbiting 3D items, cursor trails, glitch text, liquid-metal/rainbow buttons, shooting stars, and intense animated borders: they compete with exact technical evidence and can harm readability.
- Weather, social, finance, fitness, delivery, and unrelated consumer widgets: the product has no such domain state.
- Fake activity feeds, progress meters, and testimonials: operational states must come from real scans and reports.
- A generic copied dashboard or complete third-party template: Bergscope's lineage and proof structures need to reflect actual Iceberg objects and explicit permission/lifecycle limitations.

## Source and design guardrails

- [21st.dev](https://21st.dev/community/components), [Animata](https://animata.design/components), [Magic UI](https://magicui.design/docs/components), and [shadcn/ui](https://ui.shadcn.com/docs/components) were reviewed directly in the user's open browser tabs.
- Existing app dependencies are Motion for React, Lucide React, and Simple Icons. No new runtime library was added for this component selection.
- Keep the light lavender and warm-white marketing surface, dark ink/plum evidence sections, violet primary action, and blue/green/amber/red semantic states.
- Check component source/license, responsive behavior, keyboard interaction, and reduced-motion support before importing any implementation code.
