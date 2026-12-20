# LinkedIn Bio Generator

A modern, responsive web application that helps professionals, students, founders, and job seekers craft standout **LinkedIn About (Bio)** sections and matching **Headlines** in seconds.

It works out-of-the-box using a **built-in smart generation engine** (zero API keys required) and optionally upgrades generation with **Gemini AI** or **OpenAI** when configured via environment variables.

## Features

- **3 Tailored Bio Variations** per run (*Impact-Forward*, *Narrative & Warm*, and *Crisp & Recruiter-Ready*)
- **3 Matching LinkedIn Headlines** with live 220-character limit tracking
- **Customizable Voice & Structure**:
  - Career stage (Student/Graduate through Executive/Founder)
  - 6 tones (Professional, Conversational, Bold & Punchy, Storytelling, Executive, Creative)
  - 4 formats (Hook + Story + Value, Scannable Bullets, Short & Direct, Problem → Solution → Proof)
  - Short / Medium / Long lengths within LinkedIn's 2,600-character limit
  - First-person or third-person perspective, emoji intensity, target audience, SEO keywords, and custom CTA
- **Interactive Skills Chip Input** & **5 One-Click Sample Presets** (Software Engineer, Product Manager, Data Analyst, Recent Graduate, UX Designer)
- **Live Editor & Quality Score**: Real-time character count, progress bar, word count, reading time, restore draft button, and actionable polish tips
- **Realistic LinkedIn Profile Mockup Preview** with desktop `"…see more"` fold simulation (~260 chars)
- **One-Click Copy, `.txt` Export & Browser Favorites** (persisted via `localStorage`)
- **Dark / Light Theme Toggle**
- **Input Validation & Graceful Error Handling** on both client and server

## Tech Stack

- **Backend**: Python 3.10+ · Flask · Requests
- **Frontend**: Semantic HTML5 · Modern CSS (CSS variables, responsive grid) · Vanilla JavaScript
- **Testing**: Python `unittest` + Flask test client

## Project Structure

```text
web-application-development/
├── app.py                  # Flask server, API endpoints, .env loader, error handlers
├── generator.py            # Deterministic bio/headline engine + optional AI integration
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable placeholders
├── .gitignore              # Git ignore rules
├── templates/
│   └── index.html          # Responsive single-page UI
├── static/
│   ├── css/
│   │   └── styles.css      # Light/dark design system & LinkedIn preview card
│   └── js/
│       └── app.js          # Form validation, chip input, editor, preview, localStorage
└── tests/
    └── test_app.py         # Unit & API integration tests
```

## Local Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/priya8002/web-application-development.git
   cd web-application-development
   ```

2. **Create and activate a virtual environment (recommended)**
   ```bash
   python -m venv .venv
   # Windows (PowerShell)
   .venv\Scripts\Activate.ps1
   # macOS / Linux
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables (optional)**
   Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
   Update values as needed. No API key is required to run locally—leaving `GEMINI_API_KEY` and `OPENAI_API_KEY` blank automatically uses the built-in smart engine.

5. **Run the application**
   ```bash
   python app.py
   ```
   Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `HOST` | `127.0.0.1` | Host interface for Flask |
| `PORT` | `5000` | Port to listen on |
| `FLASK_DEBUG` | `false` | Enable Flask debug mode (`true` / `false`) |
| `FLASK_SECRET_KEY` | `dev-local-change-me` | Secret key for Flask sessions |
| `AI_PROVIDER` | `auto` | `auto`, `builtin`, `gemini`, or `openai` |
| `GEMINI_API_KEY` | *(blank)* | Optional Google Gemini API key |
| `OPENAI_API_KEY` | *(blank)* | Optional OpenAI API key |
| `AI_MODEL` | *(blank)* | Optional model override (e.g., `gemini-2.0-flash`, `gpt-4o-mini`) |

> Never commit your `.env` file or hardcode API keys in source code.

## API Endpoints

- `GET /api/health` — Returns server status and active generation engine mode (never exposes keys).
- `GET /api/presets` — Returns sample profile presets for quick testing.
- `POST /api/generate` — Validates input and returns 3 LinkedIn bio variations, 3 matching headlines, quality scores, and character limits.
- `POST /api/score` — Recalculates the quality score, character count, and word count for an edited bio draft.

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT License
