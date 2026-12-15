# Third-party code in the web app

No 21st.dev components are included: its registry needs a signed-in account, so the bento layout and
count-up number are written here. Libraries installed from npm (bundled into `impact/app/`, no CDN at runtime):

| Package | Licence | Source |
|---|---|---|
| react, react-dom | MIT | https://github.com/facebook/react |
| recharts | MIT | https://github.com/recharts/recharts |
| lucide-react | ISC | https://github.com/lucide-icons/lucide |
| tailwindcss, @tailwindcss/vite | MIT | https://github.com/tailwindlabs/tailwindcss |
| vite, @vitejs/plugin-react | MIT | https://github.com/vitejs/vite |
| clsx, tailwind-merge, class-variance-authority | MIT | npm |

The three 21st.dev references (automateflows/glassy-dashboard, ravikatiyar162/dashboard-1, louisstudios/peak-chart)
also need a signed-in account, so none of their code is used; the widget cards and the shaded "peak" area under the
trend line are written here in the same spirit. Cards stay solid (no glass) so text contrast stays measurable.

## Glassy look (branch track3-glassy)

- Design source: "glassy-dashboard" by @automateflows on 21st.dev (https://21st.dev/@automateflows/components/glassy-dashboard).
  **Licence not stated.** Its colour tokens and surface styles (rim, gloss, frame, card, rail) are adapted in
  `web/src/index.css`; its component code, gsap animation and remote background photo are not used.
- Drill-down style source: "dashboard-1" by @ravikatiyar162 on 21st.dev. **Licence not stated.** Layout idea only;
  no framer-motion, no avatars, no animated numbers.
