# LinkedIn Post Agent

A Streamlit web app powered by the official Groq SDK that turns raw notes into polished LinkedIn posts using a sequential 3-step agent pipeline.

## Architecture

1. **Hook & Angle Strategist** — Generates 3 opening hook options (Contrarian, Story, Actionable) grounded in your notes.
2. **LinkedIn Copywriter** — Drafts the post for your target audience, tone preset, length target, and optional CTA while avoiding clichés and fabricated metrics.
3. **Editor & Refiner** — Tightens formatting, removes fluff, checks readability, and returns critique notes alongside the final post.

## Local Setup

1. Clone the repository and enter the project folder:
   ```bash
   git clone <your-repo-url>
   cd <your-repo-folder>