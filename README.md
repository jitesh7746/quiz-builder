# AI-Powered Knowledge Quiz Builder

A production-grade quiz generation system using AI with RAG-enhanced factual accuracy, dual-provider support (Anthropic/AWS Bedrock), and clean architectural patterns.

## 🎯 Project Overview

This project implements an **MVP quiz builder** that automatically generates educational multiple-choice quizzes using Large Language Models. It demonstrates:

- **Dual-Provider Architecture**: Anthropic Claude 3.5 Sonnet (primary) with AWS Bedrock fallback
- **RAG Integration**: Wikipedia-based fact verification to prevent hallucinations
- **Self-Correction Loop**: Automatic retry with error feedback for robust quiz generation
- **Production Patterns**: Factory pattern, middleware, structured output, observability

---

## 📋 Features

### Core Requirements (MVP)
- ✅ **Web Interface**: Streamlit UI for interactive quiz taking
- ✅ **CLI Interface**: Command-line quiz generation and taking
- ✅ **REST API**: FastAPI endpoints for programmatic access
- ✅ **AI Generation**: 5 multiple-choice questions per quiz (4 options each)
- ✅ **User Interaction**: Answer selection and submission
- ✅ **Scoring**: Display score (e.g., 3/5) and correct answers
- ✅ **Clean Architecture**: Modular, testable, maintainable code

### Bonus Features Implemented
- ✅ **RAG (Retrieval-Augmented Generation)**: Wikipedia context injection for factual accuracy
- ✅ **Quiz History**: Persistent storage with SQLite, viewable in UI
- ✅ **Past Quiz Review**: Full history with question-by-question breakdown
- ✅ **Explanations**: LLM-generated feedback for each answer (correct/incorrect)
- ✅ **Statistics Dashboard**: Performance tracking with interactive charts
- ✅ **REST API**: FastAPI endpoints for programmatic access
- ✅ **Dual Providers**: Automatic fallback (Anthropic → Bedrock)

---

## 🏗️ System Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     User Interfaces                         │
│  ┌────────────────┐              ┌────────────────────────┐ │
│  │  CLI (Typer)   │              │  REST API (FastAPI)    │ │
│  └────────┬───────┘              └──────────┬─────────────┘ │
└───────────┼─────────────────────────────────┼───────────────┘
            │                                  │
            └──────────┬───────────────────────┘
                       │
┌──────────────────────┼────────────────────────────────────┐
│                 Services Layer                            │
│  ┌───────────────┐  ┌──────────────┐  ┌────────────────┐│
│  │  Generator    │  │  Evaluator   │  │ KnowledgeBank  ││
│  │  (CoT + RAG)  │  │ (Scoring)    │  │  (Wikipedia)   ││
│  └───────┬───────┘  └──────┬───────┘  └────────┬────────┘│
└──────────┼─────────────────┼──────────────────────┼───────┘
           │                 │                      │
┌──────────┼─────────────────┼──────────────────────┼───────┐
│     Provider Abstraction (Factory Pattern)               │
│  ┌────────────────────┐           ┌──────────────────┐   │
│  │ Anthropic Provider │  Fallback │ Bedrock Provider │   │
│  │ (Direct API)       │────────►  │ (boto3)          │   │
│  └────────────────────┘           └──────────────────┘   │
└──────────────────────────────────────────────────────────┘
           │                                      │
┌──────────┼──────────────────────────────────────┼─────────┐
│      Data Layer                                            │
│  ┌───────────────┐           ┌─────────────────────────┐ │
│  │ SQLite DB     │           │ Wikipedia Cache (TTL)   │ │
│  │ (Quiz History)│           │ (cachetools)            │ │
│  └───────────────┘           └─────────────────────────┘ │
└────────────────────────────────────────────────────────────┘
```

### Pipeline Flow (LangGraph-Ready)

```
Input: Topic
    │
    ▼
┌────────────────────┐
│ RetrieveContext    │ ◄── Wikipedia API (with retry + cache)
│ (RAG Step)         │
└─────────┬──────────┘
          │ context (5-sentence summary)
          ▼
┌────────────────────┐
│ GenerateQuiz       │ ◄── LLM with Chain-of-Thought prompting
│ (with context)     │
└─────────┬──────────┘
          │ quiz (Pydantic model)
          ▼
┌────────────────────┐
│ ValidateQuiz       │
│ (Schema Check)     │
└─────────┬──────────┘
          │
      Valid? ─No─► Retry (max 3x) with error feedback
          │
         Yes
          ▼
┌────────────────────┐
│ EvaluateAnswers    │ ◄── LLM-generated explanations
│ (User submission)  │
└─────────┬──────────┘
          │
          ▼
     QuizResult
```

---

## 🛠️ Technical Stack

| Component             | Technology                  | Justification                              |
| --------------------- | --------------------------- | ------------------------------------------ |
| **LLM**               | Anthropic Claude 3.5 Sonnet | Strong reasoning, native structured output |
| **Fallback LLM**      | AWS Bedrock (Claude)        | Enterprise resilience, cost optimization   |
| **Structured Output** | Pydantic + instructor       | Type-safe schema enforcement               |
| **RAG**               | Wikipedia API + cachetools  | Factual grounding, cached for performance  |
| **Retry Logic**       | tenacity                    | Exponential backoff for reliability        |
| **Web Framework**     | FastAPI                     | Async, OpenAPI docs, Pydantic integration  |
| **CLI**               | Typer + Rich                | Modern UX with colors/progress             |
| **Database**          | SQLite + SQLModel           | Simple persistence, Pydantic-compatible    |
| **Containerization**  | Docker + Compose            | Reproducible deployments                   |
| **Testing**           | pytest                      | Golden dataset for LLM quality             |

---

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- **One of:**
  - Anthropic API key, **OR**
  - AWS credentials (SSO profile or access keys)

### Option 1: Local Setup

```bash
# Clone repository
git clone <repo-url>
cd quiz-builder

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure credentials
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY or AWS credentials

# Initialize database
python -c "from quiz_builder.database import init_db; init_db()"

# Run CLI
python -m quiz_builder.cli.main generate "Photosynthesis"

# Or run API server
uvicorn quiz_builder.api.app:app --reload
```

### Option 2: Docker

```bash
# Configure credentials
cp .env.example .env
# Edit .env with your API keys

# Start services
docker-compose up -d

# Run CLI in container
docker-compose exec api python -m quiz_builder.cli.main generate "Neural Networks"

# API available at http://localhost:8000
```

---

## 📖 Usage

### Streamlit Web UI (Recommended)

```bash
# Start the web interface
streamlit run src/quiz_builder/ui/streamlit_app.py

# Opens browser at http://localhost:8501
```

**Features:**
- **Generate Quiz**: Enter topic, optionally enable Wikipedia RAG, press Enter to generate
- **Interactive Quiz Taking**: Select answers with radio buttons (no pre-selection)
- **Immediate Feedback**: Color-coded results with explanations after submission
- **Quiz History**: Browse all past quizzes with expandable details
- **Statistics Dashboard**: 
  - Performance over time (line chart)
  - Provider distribution (pie chart)
  - Score distribution (bar chart)
  - Top topics practiced (horizontal bar chart)
  - Recent performance table (last 10 quizzes)

**UI Experience:**
```
┌─────────────────────────────────────────────────────────┐
│  🎓 AI-Powered Quiz Builder                             │
│                                                          │
│  📝 Generate New Quiz  |  📚 Quiz History  |  📊 Stats   │
├─────────────────────────────────────────────────────────┤
│  Enter a topic for your quiz:                           │
│  ┌────────────────────────────────────────────────┐    │
│  │ Photosynthesis                                  │    │
│  └────────────────────────────────────────────────┘    │
│  ☑ Use Wikipedia RAG                                    │
│                                                          │
│  [🎯 Generate Quiz]                                     │
│                                                          │
│  🔄 Generating quiz on 'Photosynthesis'...              │
└─────────────────────────────────────────────────────────┘
```

### CLI Interface

```bash
# Generate and take a quiz
quiz-builder generate "Photosynthesis"

# Disable RAG (faster, but may hallucinate)
quiz-builder generate "Ancient Rome" --no-rag

# Show provider info
quiz-builder info

# Test connectivity
quiz-builder test
```

**CLI Experience:**
```
Using Anthropic provider

⠹ Generating quiz on 'Photosynthesis'...

┌─ Quiz Generated ─────────────────────────────┐
│ Photosynthesis                               │
│ Difficulty: Medium                           │
│ Questions: 5 multiple-choice                 │
└──────────────────────────────────────────────┘

Question 1 of 5

What is the primary pigment responsible for capturing light energy?

  A. Chlorophyll
  B. Carotene
  C. Xanthophyll
  D. Anthocyanin

Your answer: A

...

┌─ Results ────────────────────────────────────┐
│ Score: 4/5 (80.0%)                           │
└──────────────────────────────────────────────┘

✓ Question 1
Your answer: Chlorophyll
Correct answer: Chlorophyll
Chlorophyll is the green pigment that captures light energy...
```

### REST API

```bash
# Generate quiz
curl -X POST http://localhost:8000/api/v1/generate \
  -H "Content-Type: application/json" \
  -d '{"topic": "Photosynthesis", "use_rag": true}'

# Response:
{
  "quiz_id": 1,
  "quiz": {
    "topic": "Photosynthesis",
    "difficulty": "Medium",
    "questions": [...]
  },
  "provider_used": "Anthropic",
  "context_used": true
}

# Submit answers
curl -X POST http://localhost:8000/api/v1/submit \
  -H "Content-Type: application/json" \
  -d '{
    "quiz_id": 1,
    "answers": [
      {"question_index": 0, "selected_answer": "A"},
      {"question_index": 1, "selected_answer": "B"},
      ...
    ]
  }'

# Response:
{
  "result": {
    "score": 4,
    "total": 5,
    "percentage": 80.0,
    "details": [
      {
        "question_index": 0,
        "is_correct": true,
        "explanation": "Chlorophyll is correct because..."
      },
      ...
    ]
  }
}

# List history
curl http://localhost:8000/api/v1/history?limit=10

# Get quiz by ID
curl http://localhost:8000/api/v1/quiz/1

# Health check
curl http://localhost:8000/health
```

**API Documentation:** http://localhost:8000/docs (Swagger UI)

---

## 🔐 AWS Configuration

### Option 1: Direct Anthropic API (Simplest)

```bash
# In .env file
ANTHROPIC_API_KEY=sk-ant-api03-...
```

### Option 2: AWS Bedrock with SSO

```bash
# 1. Configure AWS SSO
aws configure sso

# 2. Login
aws sso login --profile GENAI-POC_AWSAdministratorAccess

# 3. In .env file
AWS_PROFILE=GENAI-POC_AWSAdministratorAccess
AWS_REGION=us-east-1

# Note: Leave ANTHROPIC_API_KEY empty or comment it out
```

### Option 3: AWS Access Keys

```bash
# In .env file
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1
```

### Provider Priority

The system automatically selects providers:

1. **Anthropic** (if `ANTHROPIC_API_KEY` is set)
2. **Bedrock** (if AWS credentials available)
3. **Error** (if neither configured)

Check active provider: `quiz-builder info`

---

## 🧪 Testing

```bash
# Install dev dependencies
pip install -r requirements.txt

# Run all tests
pytest -v

# Run with coverage
pytest --cov=quiz_builder --cov-report=html

# Run specific test file
pytest tests/test_providers.py -v

# Test with golden dataset
pytest tests/test_generator.py -v
```

**Golden Dataset:** `tests/golden_dataset.json` contains validated topics for regression testing.

---

## 📁 Project Structure

```
quiz-builder/
├── src/quiz_builder/
│   ├── models/              # Pydantic schemas + database models
│   │   ├── quiz.py          # Quiz, Question, Option
│   │   ├── database.py      # QuizHistory (SQLModel)
│   │   └── exceptions.py    # Custom exceptions
│   ├── providers/           # LLM provider abstraction
│   │   ├── base.py          # Abstract LLMProvider
│   │   ├── anthropic_provider.py
│   │   ├── bedrock_provider.py
│   │   └── factory.py       # Provider selection logic
│   ├── services/            # Business logic
│   │   ├── generator.py     # Quiz generation + CoT
│   │   ├── evaluator.py     # Scoring + explanations
│   │   ├── knowledge_bank.py  # Wikipedia RAG
│   │   ├── pipeline.py      # Sequential pipeline
│   │   └── steps.py         # Pipeline step implementations
│   ├── utils/               # Utilities
│   │   ├── prompts.py       # Chain-of-Thought prompts
│   │   └── validation.py    # Self-correction logic
│   ├── database/            # Database management
│   │   └── engine.py        # SQLite engine + sessions
│   ├── ui/                  # User interfaces
│   │   ├── streamlit_app.py # Streamlit web UI (3 pages)
│   │   └── views/           # UI components
│   ├── api/                 # FastAPI application
│   │   ├── app.py           # FastAPI app + middleware
│   │   ├── routes.py        # API endpoints
│   │   └── schemas.py       # Request/response models
│   └── cli/                 # Command-line interface
│       └── main.py          # Typer CLI
├── tests/                   # Test suite
│   ├── golden_dataset.json  # Validated test topics
│   ├── test_providers.py
│   └── test_generator.py
├── data/                    # SQLite database (created at runtime)
├── requirements.txt         # Python dependencies
├── pyproject.toml           # Project metadata
├── Dockerfile               # Multi-stage Docker build
├── docker-compose.yml       # Service orchestration
└── README.md                # This file
```

---

## 🎓 Design Decisions

### 1. Dual-Provider Architecture

**Why?** Resilience and cost optimization. If Anthropic API fails, automatically fallback to AWS Bedrock.

**How?** Factory pattern with credential-based selection:

```python
def get_llm_provider() -> LLMProvider:
    if ANTHROPIC_API_KEY:
        return AnthropicProvider()
    else:
        return BedrockProvider()  # Automatic fallback
```

### 2. RAG with Wikipedia

**Why?** Prevent hallucinations by grounding generation in facts.

**How?** Fetch 5-sentence Wikipedia summary, inject into LLM prompt:

```python
context = wikipedia.summary(topic, sentences=5)
prompt = f"Generate quiz on {topic}\nContext: {context}"
```

**Caching:** TTL cache (1 hour) with exponential backoff for reliability.

### 3. Chain-of-Thought Prompting

**Why?** Improves reasoning quality by forcing LLM to "think" before generating.

**Prompt:**
```
1. First, assess topic difficulty (Easy/Medium/Hard)
2. Consider key concepts to test
3. Generate 5 well-researched questions
4. Use provided context for accuracy
```

### 4. Self-Correction Loop

**Why?** LLMs occasionally return malformed JSON. Retry with error feedback.

**Flow:**
1. Generate quiz
2. If Pydantic validation fails → extract errors
3. Retry with: "Previous attempt had errors: [details]. Fix them."
4. Repeat up to 3 attempts

### 5. Sequential Pipeline (LangGraph-Ready)

**Why?** Prepare for future upgrade to LangGraph without refactoring.

**Pattern:** Each step operates on shared state dict:

```python
state = {"topic": "Photosynthesis"}
state = retrieve_context_step(state)  # adds "context"
state = generate_quiz_step(state)     # adds "quiz"
```

**Migration:** Convert steps to LangGraph nodes with minimal changes.

### 6. Structured Output with instructor

**Why?** Guarantee LLM output matches Pydantic schema.

**How?** `instructor` wraps Anthropic/Bedrock clients and enforces response_model:

```python
quiz: Quiz = client.messages.create(
    response_model=Quiz,  # instructor handles tool calling
    messages=[...]
)
```

---

## 🔮 Future Enhancements

### Immediate (Post-MVP)

- [ ] **LangGraph Migration**: Upgrade pipeline to LangGraph for visual debugging
- [ ] **Persistent Cache**: Move Wikipedia cache to SQLite for warm restarts
- [ ] **Auth**: Add API key authentication for production
- [ ] **Rate Limiting**: Implement per-user rate limits

### Long-Term

- [ ] **Multi-Topic Quizzes**: Generate quizzes spanning multiple topics
- [ ] **Difficulty Adaptation**: Adjust difficulty based on user performance
- [ ] **Vector Database**: Use embeddings for semantic RAG
- [ ] **Streaming Responses**: WebSocket-based real-time generation
- [ ] **Admin Dashboard**: React UI for quiz management

---

## 🐛 Troubleshooting

### "No valid LLM provider available"

**Cause:** Neither Anthropic nor AWS credentials configured.

**Fix:**
```bash
# Option 1: Add Anthropic key
echo "ANTHROPIC_API_KEY=sk-ant-..." >> .env

# Option 2: Configure AWS
aws configure sso
aws sso login --profile YOUR_PROFILE
```

### "Bedrock throttled request"

**Cause:** AWS Bedrock rate limit exceeded.

**Fix:** Implement exponential backoff (already in code) or increase service quotas.

### "Wikipedia API timeout"

**Cause:** Network issues or rate limiting.

**Fix:** Retry automatically handled by `tenacity`. Check network connectivity.

### SQLite "database is locked"

**Cause:** Multiple processes accessing database concurrently.

**Fix:** Use `check_same_thread=False` in engine config (already configured).


