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
┌─────────────────────────────────────────────────────────────────────┐
│                        User Interfaces                              │
│  ┌──────────────┐                          ┌────────────────────┐  │
│  │ Streamlit UI │                          │  REST API (FastAPI)│  │
│  │ (Web App)    │                          │                    │  │
│  └──────┬───────┘                          └──────────┬─────────┘  │
└─────────┼──────────────────────────────────────────────┼───────────┘
          │                                              │
          └──────────────────┬───────────────────────────┘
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

### Pipeline Flow (LangGraph StateGraph)

**State Machine Implementation:**

```
                    ┌─────────────────────┐
                    │   QuizState         │
                    │  ─────────────────  │
                    │  • topic            │
                    │  • context          │
                    │  • quiz             │
                    │  • errors []        │
                    │  • iterations       │
                    │  • node_log []      │
                    └──────────┬──────────┘
                               │
                          START│
                               ▼
                    ┌────────────────────┐
                    │  research_node     │ ◄── Wikipedia RAG
                    │  (Fetch context)   │     (5 sentences)
                    └─────────┬──────────┘
                              │
                              ▼
                    ┌────────────────────┐
                    │  generator_node    │ ◄── LLM + CoT prompting
                    │  (Create quiz)     │     + error feedback
                    └─────────┬──────────┘
                              │
                              ▼
                    ┌────────────────────┐
                    │  validator_node    │
                    │  (Check quality)   │
                    └─────────┬──────────┘
                              │
                     ┌────────┴────────┐
                     │  Conditional    │
                     │  should_retry?  │
                     └────────┬────────┘
                              │
              ┌───────────────┴────────────────┐
              │                                │
        errors &&                          no errors ||
       iterations < 3                     iterations >= 3
              │                                │
              │                                │
              ▼                                ▼
    ┌─────────────────┐                      END
    │  generator_node │                (Quiz ready)
    │   (Retry)       │
    └─────────────────┘
              │
              └─────────► validator_node
                         (loop max 3x)
```

**Node Responsibilities:**
- `research_node`: Wikipedia retrieval with caching (optional, graceful degradation)
- `generator_node`: LLM quiz generation with Chain-of-Thought + error feedback from retries
- `validator_node`: Schema validation (5 questions, 4 options, explanations, factual alignment)
- `should_retry`: Conditional edge routing based on errors and iteration count

**Key Features:**
- **Observability**: Each node logs to `node_log` for execution tracing
- **Idempotent**: Nodes operate on immutable state for reproducibility
- **Self-Correction**: Validation errors feed back to generator for up to 3 retries
- **Graceful Degradation**: Wikipedia failures don't block the workflow

---

## 🛠️ Technical Stack

| Component             | Technology                  | Justification                               |
| --------------------- | --------------------------- | ------------------------------------------- |
| **LLM**               | Anthropic Claude 3.5 Sonnet | Strong reasoning, native structured output  |
| **Fallback LLM**      | AWS Bedrock (Claude)        | Enterprise resilience, cost optimization    |
| **Structured Output** | Pydantic + instructor       | Type-safe schema enforcement                |
| **RAG**               | Wikipedia API + cachetools  | Factual grounding, cached for performance   |
| **Orchestration**     | LangGraph                   | Stateful workflows with conditional routing |
| **Retry Logic**       | tenacity                    | Exponential backoff for reliability         |
| **Web Framework**     | FastAPI                     | Async, OpenAPI docs, Pydantic integration   |
| **Web UI**            | Streamlit + Plotly          | Interactive dashboards, rapid development   |
| **Database**          | SQLite + SQLModel           | Simple persistence, Pydantic-compatible     |
| **Containerization**  | Docker + Compose            | Reproducible deployments                    |
| **Testing**           | pytest                      | Golden dataset for LLM quality              |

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

# Run Streamlit UI
streamlit run src/quiz_builder/ui/streamlit_app.py

# Or test LangGraph workflow directly
python -m quiz_builder.graph.test_workflow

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

# Access Streamlit UI at http://localhost:8501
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

### LangGraph Workflow (Direct)

```bash
# Test the LangGraph state machine directly
python -m quiz_builder.graph.test_workflow

# Output shows node execution log and state transitions:
# 🔍 [RESEARCH NODE] Fetching context for 'Photosynthesis'...
# ✓ [RESEARCH NODE] Retrieved context (450 chars)
# 🤖 [GENERATOR NODE] Generating quiz for 'Photosynthesis' (iteration 0)...
# ✓ [GENERATOR NODE] Generated quiz with 5 questions
# 🔎 [VALIDATOR NODE] Validating quiz...
# ✓ [VALIDATOR NODE] Quiz is valid!
# ✓ [WORKFLOW] Quiz generation complete!
```

**Key Features:**
- Full observability with node-level logging
- Automatic retry with error feedback (max 3 iterations)
- State persistence across nodes for debugging
- Graceful degradation when Wikipedia is unavailable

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

Check active provider in Streamlit sidebar or via API `/health` endpoint.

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
│   ├── graph/               # LangGraph workflow (NEW)
│   │   ├── state.py         # QuizState TypedDict
│   │   ├── nodes.py         # research/generator/validator nodes
│   │   ├── workflow.py      # StateGraph definition
│   │   └── test_workflow.py # Test script
│   ├── services/            # Business logic
│   │   ├── generator.py     # Quiz generation + CoT
│   │   ├── evaluator.py     # Scoring + explanations
│   │   ├── knowledge_bank.py  # Wikipedia RAG
│   │   ├── pipeline.py      # Sequential pipeline (legacy)
│   │   └── steps.py         # Pipeline step implementations (legacy)
│   ├── utils/               # Utilities
│   │   ├── prompts.py       # Chain-of-Thought prompts
│   │   └── validation.py    # Self-correction logic
│   ├── database/            # Database management
│   │   └── engine.py        # SQLite engine + sessions
│   ├── ui/                  # User interfaces
│   │   ├── streamlit_app.py # Streamlit web UI (3 pages)
│   │   └── views/           # UI components
│   └── api/                 # FastAPI application
│       ├── app.py           # FastAPI app + middleware
│       ├── routes.py        # API endpoints
│       └── schemas.py       # Request/response models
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

### 5. LangGraph State Machine vs. Simple Chain

**Architectural Tradeoff: Why State Machine?**

We chose **LangGraph's StateGraph** over a simple LangChain sequential chain for several critical production requirements:

**State Machine Advantages:**
1. **Observable Retry Logic**: LangGraph's conditional edges allow transparent retry routing (validator → generator) with full state visibility. A simple chain would require manual exception handling and state tracking.

2. **Idempotent Nodes**: Each node (`research`, `generator`, `validator`) operates on immutable state, making debugging and testing trivial. Simple chains often mutate variables, leading to non-reproducible errors.

3. **Graceful Degradation**: If Wikipedia RAG fails, the workflow continues without blocking. A chain would require complex try-catch pyramids to handle partial failures.

4. **Audit Trail**: The `node_log` field automatically tracks execution path (e.g., `["research", "generator", "validator", "generator", "validator"]`), invaluable for debugging self-correction loops. Chains lack native execution tracing.

5. **Future-Proof**: Adding parallel nodes (e.g., multi-source RAG), human-in-the-loop approvals, or A/B testing is trivial with StateGraph. Chains require complete refactoring.

**Tradeoffs Accepted:**
- **Complexity**: LangGraph requires understanding graph primitives vs. simple `.pipe()` chaining
- **Overhead**: StateGraph adds ~50ms latency per node vs. direct function calls
- **Dependencies**: Adds `langgraph` dependency (~20MB)

**When to Use Chain Instead:**
- Single LLM call with no retry logic (e.g., sentiment analysis)
- Purely sequential steps with no conditional branching
- Prototyping where observability isn't critical

**Our Decision:** The self-correction loop (up to 3 retries with error feedback) and RAG fallback handling justify the state machine complexity. For this project, demonstrating production-grade error handling outweighs the simplicity of a chain.

**Migration Path:** The existing `services/pipeline.py` maintains chain-like simplicity for backward compatibility. New features use LangGraph in `graph/` module.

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


