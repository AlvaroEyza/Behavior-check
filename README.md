# Chat Behavior Report

A small web app where a person chats with a local AI bot and then receives a report about their behavior patterns, with their explicit consent. The participant reads the report first and decides whether to share it with the person running the app.

Everything runs on your own computer. The model runs locally through [Ollama](https://ollama.com), so messages are not sent to an online service.

## How it works

1. **Consent screen.** The participant types their full name, confirms they are 18 or older, and ticks which sensitive topics the AI may guess about: health, sexual orientation, religion and politics. Any of them can be left unticked.
2. **Chat.** A simple web page. The bot replies through the local model and never steers the conversation toward sensitive topics. Messages are saved to a CSV file.
3. **Report.** When the participant finishes, a second prompt asks the model for observable behavior patterns and, for the accepted topics only, guesses with a quote as evidence and a confidence level. If the chat doesn't give enough evidence, the model says so.
4. **Review.** The participant sees the report first and chooses to share it or delete it. Either way, their chat is erased from the CSV. Only shared reports are kept.

## Responsible use

- Use it only with informed consent, and only with adults.
- The guesses come from a short chat with a small model and can be wrong. Don't use them to make decisions about people.
- Data protection laws apply, for example Peru's Ley 29733 and its regulation, or the GDPR in the EU. Sensitive data such as health, sexual life, religion and political opinions usually needs explicit, written consent. This project is not legal advice, so check the rules that apply to you.
- While a chat is in progress, `data/messages.csv` can be opened by whoever runs the app. Tell participants what you will and won't read.

## Requirements

- Python 3.9 or newer
- [Ollama](https://ollama.com), installed and running
- A model pulled in Ollama. The default is `gemma4:12b` (about 8 GB, comfortable with 16 GB of RAM)

## Installation

```bash
ollama pull gemma4:12b
pip install -r requirements.txt
python app.py
```

Then open <http://127.0.0.1:5000> in your browser.

## Configuration

The settings are at the top of `app.py`:

| Setting | What it does |
| --- | --- |
| `MODEL` | Name of the Ollama model, as shown by `ollama list`. For example `gemma4:12b` or `qwen3.5:9b`. |
| `OWNER_NAME` | The name shown to participants on the consent and review screens. |
| `TOPICS` | The sensitive topics offered on the consent screen. |
| `SYSTEM` | The prompt that sets how the chat bot behaves. |
| `ANALYST` | The prompt that writes the report. |

`import ollama` talks to the Ollama app on your computer, so no file path is needed, only the model name. To let other devices on your network open the page, change `host="127.0.0.1"` to `host="0.0.0.0"` in the last line of `app.py`.

## Data

Files are created in the `data/` folder:

| File | Contents |
| --- | --- |
| `messages.csv` | Chat messages while a session is open. Erased when the participant decides. |
| `consents.csv` | Session id, time, name and accepted topics for each participant. |
| `approved_reports.csv` | Reports that participants chose to share. |

The `data/` folder is listed in `.gitignore` so personal data is never uploaded to GitHub.

## Project structure

```
app.py             Flask server, CSV storage and calls to Ollama
index.html         Consent, chat and review screens
requirements.txt   Python dependencies
```

## Limitations

- CSV files are not encrypted. A real database would suit more than a few participants at a time.
- Sessions are kept in memory, so restarting the server loses open chats and reports waiting for review.
- There is no login. Use it on your own computer or network, and add HTTPS and authentication before exposing it to the internet.
- The interface is in English.

## Built with

- Python and [Flask](https://flask.palletsprojects.com)
- [Ollama](https://ollama.com) with Gemma 4 as the default model
- Developed with the help of [Claude](https://claude.ai) by Anthropic, which helped write the code and the analysis prompt
