# OpenAI-Style Data Agent

A production-quality data agent inspired by OpenAI's in-house data agent, enabling natural language queries over structured financial data with self-correcting reasoning, multi-layered context, and continuous learning.

Inspired by OpenAI's in-house data agent: https://openai.com/index/inside-our-in-house-data-agent/

## Features

- **Natural Language Queries**: Ask questions about your data in plain English
- **Self-Correcting Agent**: Automatically detects and recovers from errors
- **Six-Layer Context System**: Schema, annotations, code enrichment, knowledge base, memory, and runtime context
- **Multi-Interface**: REST API, CLI, Streamlit Web UI
- **RAG-Enhanced**: Vector search for relevant context retrieval
- **Learning Memory**: Saves corrections and learnings for future queries
- **Evaluation Framework**: Built-in testing and grading system

---

## What Makes This Agent Different?

Most data agents and text-to-SQL systems are **stateless query translators** - they convert questions to SQL and return results. This system is fundamentally different: it's a **learning, self-improving agent** that gets smarter over time.

### Comparison with Traditional Approaches

| Capability | Traditional Text-to-SQL | Basic LLM Chatbots | **This Data Agent** |
|------------|------------------------|-------------------|---------------------|
| Natural language queries | ✅ | ✅ | ✅ |
| Schema awareness | ✅ | ❌ | ✅ |
| Error recovery | ❌ | ❌ | ✅ **Self-correcting** |
| Learns from mistakes | ❌ | ❌ | ✅ **Memory system** |
| Business context | ❌ | ❌ | ✅ **6-layer context** |
| Remembers preferences | ❌ | ❌ | ✅ **Personal memory** |
| Understands data lineage | ❌ | ❌ | ✅ **Code enrichment** |
| Institutional knowledge | ❌ | ❌ | ✅ **RAG pipeline** |

### Key Advancements

#### 1. Self-Improvement Through Memory

Unlike stateless systems, this agent **learns and remembers**:

```
User: "What's our revenue?"
Agent: [Generates wrong query, gets empty results]
Agent: [Detects issue, investigates, corrects approach]
Agent: [Saves learning: "Revenue = SUM(credit_amount) for revenue accounts"]
Agent: "Total revenue is $4.5M"

--- Next session ---
User: "Show me revenue by quarter"
Agent: [Retrieves memory, applies learned pattern correctly on first try]
```

The memory system captures:
- **Corrections**: When the agent fixes its own mistakes
- **Patterns**: Successful query patterns for reuse
- **Caveats**: Data quirks and edge cases
- **Preferences**: User-specific formatting and terminology

#### 2. Six-Layer Context System

Most agents only see schema. This agent has **deep contextual understanding**:

| Layer | What It Provides | Example |
|-------|-----------------|---------|
| **Schema** | Table structures, relationships | "accounts.id → transactions.account_id" |
| **Annotations** | Business descriptions, caveats | "Revenue accounts use credit_amount, not debit" |
| **Code Enrichment** | How data is produced | "This table is populated by the nightly ETL job" |
| **Knowledge Base** | Docs, wikis, tribal knowledge | "Q4 numbers exclude the APAC region" |
| **Memory** | Learned corrections, preferences | "User prefers charts over tables" |
| **Runtime** | Live data inspection | "This column has 15% NULL values" |

#### 3. Self-Correcting Reasoning (ReAct Loop)

The agent doesn't just fail on errors - it **investigates and recovers**:

```
┌─────────────────────────────────────────────────────────────┐
│  OBSERVE: Empty result from revenue query                   │
│     ↓                                                       │
│  THINK: "Zero revenue seems wrong. Let me investigate..."   │
│     ↓                                                       │
│  ACT: Sample the transactions table, check account types    │
│     ↓                                                       │
│  EVALUATE: "Ah, I used debit_amount instead of credit"      │
│     ↓                                                       │
│  LEARN: Save correction to memory for future queries        │
│     ↓                                                       │
│  RETRY: Execute corrected query → Success!                  │
└─────────────────────────────────────────────────────────────┘
```

#### 4. Specialized Agent Handoffs

Complex tasks are delegated to **specialist agents**:

- **SQLExpert**: Optimizes complex queries, debugs errors
- **Visualizer**: Creates appropriate charts and graphs

```python
# Main agent recognizes complexity and hands off
User: "Create a visualization of revenue trends with forecast"
DataAgent → Visualizer: "Create time series chart with trend line"
```

#### 5. Transparent Reasoning

Every response includes:
- The SQL query executed (so users can verify)
- Explanation of the approach
- Links to source data
- Confidence indicators

This builds trust and allows domain experts to validate results.

#### 6. Production-Ready Evaluation

Built-in evaluation framework to **measure and improve accuracy**:

```bash
python -m src.evaluation.eval_runner --suite data/evals/financial_queries.yaml
```

- SQL semantic comparison (different queries, same results = pass)
- DataFrame result matching
- LLM-based grading for natural language quality
- Regression detection across versions

### Why These Advancements Matter

| Problem with Basic Agents | How This Agent Solves It |
|--------------------------|-------------------------|
| "It keeps making the same mistake" | Memory persists learnings across sessions |
| "It doesn't understand our business" | Annotations and knowledge base provide context |
| "I can't trust the results" | Transparent reasoning shows SQL and sources |
| "It fails silently on errors" | Self-correction investigates and recovers |
| "Every user starts from scratch" | Global memory shares learnings org-wide |
| "It can't handle complex questions" | Specialist agents handle advanced tasks |

---

## Quick Start

### Prerequisites

- Python 3.10+
- OpenAI API key

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd openai_data_agent_clone

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -e .

# Set up environment
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

### Initialize Sample Data

```bash
# Create the sample financial database
python data/sample_warehouse/seed_data.py
```

### Run the Agent

**Interactive CLI:**
```bash
python -m src.interfaces.cli interactive
```

**REST API:**
```bash
python -m src.interfaces.cli serve
# API available at http://localhost:8000
```

**Streamlit Web UI:**
```bash
streamlit run web/app.py
# UI available at http://localhost:8501
```

## Usage Examples

### CLI

```bash
# Interactive mode
$ python -m src.interfaces.cli interactive

You: What was our total revenue in 2024?
Agent: Based on the transactions data, total revenue for 2024 was $X,XXX,XXX...

You: /tables
# Lists all available tables

You: /schema accounts
# Shows the accounts table schema

You: /sql SELECT * FROM customers LIMIT 5
# Executes SQL directly
```

### API

```bash
# Query the agent
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What are our top 5 customers by revenue?"}'

# Execute SQL directly
curl -X POST http://localhost:8000/api/sql \
  -H "Content-Type: application/json" \
  -d '{"query": "SELECT * FROM customers LIMIT 5"}'

# Get schema
curl http://localhost:8000/api/schema
```

### Python

```python
from src.agents.data_agent import create_data_agent, DataAgentConfig, run_agent_sync

# Create agent
config = DataAgentConfig(db_path="./data/sample_warehouse/financial.duckdb")
agent = create_data_agent(config=config)

# Run query
response = run_agent_sync(agent, "What is our net income for 2024?")
print(response)
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     ENTRY POINTS                             │
│   Web UI  │  CLI Tool  │  REST API  │  MCP Server           │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   AGENT ORCHESTRATOR                         │
│   ┌─────────────────────────────────────────────────────┐   │
│   │              ReAct Loop (OpenAI Agents SDK)          │   │
│   │   Observe → Think → Act → Evaluate → (repeat)        │   │
│   └─────────────────────────────────────────────────────┘   │
│   Specialized Agents: SQLExpert, Visualizer                  │
└─────────────────────────┬───────────────────────────────────┘
                          │
          ┌───────────────┴───────────────┐
          ▼                               ▼
┌─────────────────────┐     ┌──────────────────────────────────┐
│     TOOL LAYER      │     │        CONTEXT LAYER              │
│  - SQL Executor     │     │  Layer 1: Schema Metadata         │
│  - SQL Generator    │     │  Layer 2: Human Annotations       │
│  - Visualizer       │     │  Layer 3: Code Enrichment         │
│  - Code Runner      │     │  Layer 4: Knowledge Base          │
└─────────────────────┘     │  Layer 5: Memory (Global/Personal)│
                            │  Layer 6: Runtime Context         │
                            └──────────────────────────────────┘
                                          │
                                          ▼
                            ┌──────────────────────────────────┐
                            │          DATA LAYER               │
                            │  DuckDB  │  ChromaDB  │  Memory   │
                            └──────────────────────────────────┘
```

## Project Structure

```
openai_data_agent_clone/
├── src/
│   ├── agents/           # Agent definitions (OpenAI Agents SDK)
│   ├── context/          # Six-layer context system
│   ├── retrieval/        # RAG pipeline (embeddings, vector store)
│   ├── tools/            # Tool implementations
│   ├── api/              # FastAPI REST API
│   ├── interfaces/       # CLI interface
│   └── evaluation/       # Evaluation framework
├── web/                  # Streamlit web application
├── data/
│   ├── sample_warehouse/ # DuckDB database and schema
│   ├── annotations/      # Table/column descriptions (YAML)
│   ├── knowledge/        # Knowledge base documents
│   └── evals/            # Evaluation test cases
├── config/
│   ├── settings.yaml     # Application configuration
│   └── prompts/          # System prompts
├── tests/                # Test suite
├── docker-compose.yml    # Docker deployment
└── pyproject.toml        # Project dependencies
```

## Configuration

Edit `config/settings.yaml` to customize:

```yaml
llm:
  model: "gpt-4o"           # Or gpt-4o-mini for faster responses
  temperature: 0.1

database:
  path: "./data/sample_warehouse/financial.duckdb"
  query_timeout_seconds: 30

memory:
  global_memory_path: "./data/memory/global.json"
```

## Evaluation

Run the evaluation suite:

```bash
# Run financial queries evaluation
python -m src.evaluation.eval_runner \
  --suite data/evals/financial_queries.yaml \
  --output data/eval_results/results.json

# Without LLM grading (faster)
python -m src.evaluation.eval_runner \
  --suite data/evals/financial_queries.yaml \
  --no-llm-grading
```

## Docker Deployment

```bash
# Build and run with Docker Compose
docker-compose up -d

# API: http://localhost:8000
# Web UI: http://localhost:8501
```

## Key Design Principles

Based on OpenAI's lessons learned building their internal data agent:

### 1. Less is More
Consolidated, non-overlapping tools. Instead of dozens of specialized tools, we have a few powerful ones (`execute_sql`, `search_schema`, `retrieve_context`, `save_memory`) that the agent combines intelligently.

### 2. Guide the Goal, Not the Path
High-level instructions tell the agent *what* to achieve, not *how* to do it step-by-step. This allows the LLM to reason and adapt to unexpected situations rather than following brittle scripts.

### 3. Meaning Lives in Code
Data doesn't exist in isolation - it's produced by ETL jobs, business processes, and human decisions. The code enrichment layer helps the agent understand *where data comes from* and *what it really means*.

### 4. Transparency Over Black Boxes
Every response exposes the reasoning: the SQL query executed, the tables accessed, and the logic applied. Users can verify results and build trust in the system.

### 5. Self-Improvement Through Memory
The agent captures corrections and learnings in persistent memory. Mistakes become lessons; edge cases become documented patterns. The system gets smarter with every interaction.

### 6. Context is Everything
A query like "show me revenue" is ambiguous without context. The six-layer context system provides schema, business rules, data lineage, institutional knowledge, learned patterns, and live data inspection - everything needed to answer correctly.

## Tech Stack

| Component | Technology |
|-----------|------------|
| Agent Framework | OpenAI Agents SDK |
| LLM | GPT-4o / GPT-4o-mini |
| Embeddings | text-embedding-3-small |
| Data Warehouse | DuckDB |
| Vector Store | ChromaDB |
| API | FastAPI |
| CLI | Typer + Rich |
| UI | Streamlit |

## License

MIT
