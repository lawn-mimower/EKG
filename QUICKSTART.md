# ⚡ Quick Start Guide

Get up and running with the Cognitive Knowledge Fabric PoC in 5 minutes.

## Prerequisites Checklist

- [ ] Docker Desktop installed and running
- [ ] Python 3.9+ installed
- [ ] Google Gemini API key ([Get one here](https://makersuite.google.com/app/apikey))

## Setup Steps

### 1. Create .env file (1 minute)

```bash
cp .env.example .env
```

Edit `.env` and add your Gemini API key:
```
GEMINI_API_KEY=your_actual_api_key_here
```

### 2. Start Docker containers (1 minute)

```bash
docker-compose up -d
```

Wait 15 seconds for databases to initialize.

### 3. Initialize MySQL (1 minute)

**Option A - Using Docker (easiest):**
```bash
docker exec -i ekg_mysql mysql -u root -pmysql ekg_db < sql_setup.sql
```

**Option B - Using DBeaver/MySQL Workbench:**
1. Connect to `localhost:3306`, database `ekg_db`, user `root`, password `mysql`
2. Open and run `sql_setup.sql`

### 4. Install Python packages (1 minute)

```bash
# Optional but recommended: create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 5. Verify setup (30 seconds)

```bash
python verify_setup.py
```

All checks should pass ✅

### 6. Run the application (30 seconds)

```bash
streamlit run app.py
```

Browser opens automatically at `http://localhost:8501`

## First Steps in the App

1. **Click "🔨 Build EKG"**
   - Wait for ingestion to complete (~10-20 seconds)
   - You'll see success messages for MySQL, JSON, and TXT ingestion

2. **Ask a question**
   - Try: "Which female employee manages the most projects?"
   - Click "🔍 Ask"
   - View the answer with sources and graph visualization

## Example Questions to Try

```
Which female employee manages the most projects?
What concerns were raised by Jane Doe?
Who attended the meeting on November 4th?
What tasks are assigned to Mark Wilson?
Show me all Timeline concerns
Which projects are at risk?
Who manages Project Phoenix?
```

## Troubleshooting

**Docker not running:**
```bash
# Start Docker Desktop, then:
docker-compose up -d
```

**Connection errors:**
```bash
# Check container status:
docker-compose ps

# View logs:
docker-compose logs mysql
docker-compose logs neo4j
```

**Need to reset everything:**
```bash
# Stop and remove containers:
docker-compose down -v

# Start fresh:
docker-compose up -d
# Wait 15 seconds
docker exec -i ekg_mysql mysql -u root -pmysql ekg_db < sql_setup.sql
```

## What's Next?

- Read [README.md](README.md) for detailed documentation
- Explore the graph in Neo4j Browser: `http://localhost:7474`
- Add your own data sources
- Customize the AI extraction prompts

## Architecture at a Glance

```
Data Sources              Knowledge Graph         Query Interface
───────────              ───────────────         ───────────────
MySQL          ─┐
               │
JSON files     ├──→   Neo4j Graph   ──→   Natural Language Q&A
               │        (Unified)          + Source Citations
TXT + AI       ─┘                          + Visualization
```

## Support

- Check [README.md](README.md) for full documentation
- See troubleshooting section for common issues
- Verify setup with `python verify_setup.py`

---

**Ready to explore your knowledge graph! 🚀**
