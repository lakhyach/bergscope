# Bergscope website design direction

## Reference audit

Reviewed the public pages on 10 December 2026:

- Datastrato homepage: https://datastrato.ai/
- Datastrato product page: https://datastrato.ai/product/

Live page inspection confirmed that the reference uses a different narrative on each route. The homepage introduces the platform, establishes its ecosystem/social proof, previews an upcoming capability, then explains its architecture and solutions. The product page has a dedicated product hero, reference architecture, solution tabs, product imagery, a current-release feature section, and roadmap material. The Product menu is a large white floating panel with a dark brand panel, roomy lavender destination cards, and a separate footer action.

## Bergscope route mapping

- `/`: storage-accountability introduction, supported Iceberg ecosystem, roadmap themes, reference architecture, solution workflows, product output, safe sandbox, and conversion sections.
- `/product`: a product-specific evidence-platform introduction followed by the detailed architecture, solutions, product views, sandbox, current capabilities, roadmap, pricing, and CTA.

The reference's customer logo strip is not copied: Bergscope has no verified customer endorsements. Bergscope instead shows the actual supported Iceberg ecosystem and its technology marks.

## Visual system

- **Typography:** Inter Tight for navigation, body copy, and the Bergscope wordmark; Space Grotesk for display headings; JetBrains Mono for technical labels.
- **Color:** ink `#14102e`, body `#363052`, violet `#5b3bd6`, bright violet `#6a4be6`, lavender canvas `#f5f3fd`, and dark section `#14102e` with restrained violet corner light.
- **Layout:** centered content with a 1240px maximum width and 48px desktop gutters; responsive single-column layouts below tablet width.
- **Interaction:** compact pill-free nav controls, an animated underline, a soft-lift purple primary action, keyboard-dismissible Product menu, and clear visible focus styles.
- **Panels:** white surfaces, fine violet-gray borders, modest radii, subtle shadows; dark areas use high-contrast lavender text and localized violet glow.

## Changes applied

- Made the roadmap disclaimer a high-contrast, bordered callout so its non-committal status is visible against the dark roadmap background.
- Matched the sandbox canvas to the light product-section palette, clarified its section spacing, and strengthened the boundary around the runnable sandbox panel.
- Expanded the Product menu and its cards to give all six actual product destinations enough room for readable descriptions; its footer now directs visitors to the no-credential sandbox.
- Set the wordmark to the tighter Inter Tight family used for the site's navigation and adjusted letter spacing.
- Gave `/product` a distinct evidence-platform hero and placed the roadmap in the product-page sequence, while the homepage places upcoming roadmap themes after the ecosystem introduction.

## Implementation references

- `apps/web/app/page.tsx` — home and product page section composition.
- `apps/web/app/globals.css` — shared type, layout, color, menu, and section styles.
- `apps/web/components/product-menu.tsx` — interactive product destination menu.
