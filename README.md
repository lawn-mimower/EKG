# 🧠 Cognitive Knowledge Fabric PoC (v2)

A truth-grounded knowledge graph system that ingests multi-source data (MySQL, JSON, TXT) into a unified Neo4j graph and enables natural language querying with full source provenance tracking.

## 🌟 Features

- **Multi-Source Data Ingestion**: Combines structured (MySQL), semi-structured (JSON), and unstructured (TXT) data sources
- **AI-Powered Entity Extraction**: Uses Google Gemini to extract entities and relationships from unstructured text
- **Natural Language Querying**: Ask questions in plain English using Text-to-Cypher translation
- **Full Source Provenance**: Every node and relationship tracks its origin for complete transparency
- **Interactive Visualization**: PyVis-powered graph visualizations of query results
- **Simple Streamlit UI**: Clean, intuitive interface for building and querying the knowledge graph

## 📋 Prerequisites

- Docker and Docker Compose
- Python 3.9 or higher
- Google Gemini API key ([Get one here](https://makersuite.google.com/app/apikey))
- A database client (DBeaver, MySQL Workbench, or mysql CLI) to run SQL setup scripts

## 🚀 Quick Start Guide

### Step 1: Clone and Navigate to Project

```bash
cd /Users/mihirmohite/EKG
```

### Step 2: Create Environment File

Copy the example environment file and add your credentials:

```bash
cp .env.example .env
```

Edit `.env` and add your Google Gemini API key:

```env
GEMINI_API_KEY=your_actual_gemini_api_key_here
```

**Important**: Keep all other values as-is unless you want to customize database passwords.

### Step 3: Start Docker Containers

Start MySQL and Neo4j using Docker Compose:

```bash
docker-compose up -d
```

Verify containers are running:

```bash
docker-compose ps
```

You should see:
- `ekg_mysql` running on port 3306
- `ekg_neo4j` running on ports 7474 (HTTP) and 7687 (Bolt)

### Step 4: Set Up MySQL Database

Connect to MySQL using your preferred database client:

**Connection Details:**
- Host: `localhost`
- Port: `3306`
- Database: `ekg_db`
- Username: `root`
- Password: `mysql`

**Using DBeaver:**
1. Create a new MySQL connection with the above details
2. Open `sql_setup.sql`
3. Execute the script to create tables and insert sample data

**Using mysql CLI (command line):**
```bash
docker exec -i ekg_mysql mysql -u root -pmysql ekg_db < sql_setup.sql
```

**Using MySQL Workbench:**
1. Add a new connection with the above details
2. Open SQL Editor
3. Load and execute `sql_setup.sql`

### Step 5: Verify Sample Data Files

Ensure the following files exist in the `data/` directory:
- `data/tasks.json` - Semi-structured task assignments
- `data/meeting_notes_2025-11-04.txt` - Unstructured meeting notes

These files are already created in the repository.

### Step 6: Install Python Dependencies

Create a virtual environment (recommended):

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

Install required packages:

```bash
pip install -r requirements.txt
```

### Step 7: Run the Application

Start the Streamlit application:

```bash
streamlit run app.py
```

The application will open in your browser at `http://localhost:8501`.

## 📖 Using the Application

### Building the Knowledge Graph

1. Click the **"🔨 Build EKG"** button
2. Wait for the ingestion process to complete (you'll see progress messages)
3. When successful, you'll see "EKG Built Successfully!"

**What happens during ingestion:**
- MySQL data (employees, projects, managers) → Neo4j nodes and relationships
- JSON data (tasks) → Task nodes linked to Projects and Employees
- TXT files (meeting notes) → AI extracts Meetings, Concerns, and relationships

### Asking Questions

1. Enter a natural language question in the text area
2. Click the **"🔍 Ask"** button
3. View the natural language answer with source citations on the left
4. Explore the interactive graph visualization on the right

**Example Questions:**

- "Which female employee manages the most projects?"
- "What concerns were raised by Jane Doe?"
- "Who attended the meeting on November 4th?"
- "What tasks are assigned to Mark Wilson?"
- "Show me all concerns about Project Phoenix"
- "Which projects are at risk?"

### Understanding the Results

**Answer Section:**
- Natural language response to your question
- **Sources:** list showing which data sources contributed to the answer
  - `mysql/employees`, `mysql/projects`, `mysql/project_managers`
  - `data/tasks.json`
  - `data/meeting_notes_2025-11-04.txt`

**Graph Visualization:**
- Interactive graph showing nodes and relationships
- Hover over nodes/edges to see properties
- Different colors for different node types:
  - 🔴 Employees
  - 🔵 Projects
  - 💙 Tasks
  - 🟠 Meetings
  - 💛 Concerns

## 🔧 Troubleshooting

### Docker Issues

**Containers won't start:**
```bash
# Check logs
docker-compose logs mysql
docker-compose logs neo4j

# Restart containers
docker-compose down
docker-compose up -d
```

**Port conflicts:**
If ports 3306, 7474, or 7687 are already in use, edit `docker-compose.yml` to use different ports.

### MySQL Connection Errors

**"Cannot connect to MySQL":**
- Verify Docker container is running: `docker-compose ps`
- Check credentials in `.env` match those in `docker-compose.yml`
- Wait 10-15 seconds after starting containers for databases to initialize

### Neo4j Connection Errors

**"Failed to connect to Neo4j":**
- Access Neo4j browser at `http://localhost:7474`
- Verify username: `neo4j`, password: `password`
- Check Neo4j logs: `docker-compose logs neo4j`

### Gemini API Issues

**"Gemini API key not configured":**
- Ensure `GEMINI_API_KEY` is set in `.env` file
- Verify your API key is valid at [Google AI Studio](https://makersuite.google.com/app/apikey)
- Restart Streamlit after updating `.env`

**"Failed to parse LLM response as JSON":**
- The AI extraction may occasionally fail to return valid JSON
- Try rebuilding the EKG
- Check that your API key has sufficient quota

### Data Ingestion Issues

**"JSON file not found":**
- Verify `data/tasks.json` exists
- Check file permissions

**"No .txt files found":**
- Verify `data/meeting_notes_2025-11-04.txt` exists
- Ensure files have `.txt` extension

## 🏗️ Architecture

### System Components

```
┌─────────────────────────────────────────────────────────────┐
│                     Streamlit UI (app.py)                   │
│  ┌──────────────┐              ┌──────────────────────┐    │
│  │  Build EKG   │              │   Ask Question       │    │
│  └──────┬───────┘              └──────┬───────────────┘    │
│         │                              │                     │
└─────────┼──────────────────────────────┼─────────────────────┘
          │                              │
          ▼                              ▼
┌─────────────────────┐        ┌──────────────────────┐
│ Ingestion Pipeline  │        │   Query Engine       │
│  • MySQL → Neo4j            │  • Text-to-Cypher    │
│  • JSON → Neo4j    │        │  • Execute Query     │
│  • TXT+AI → Neo4j  │        │  • Extract Sources   │
└─────────────────────┘        │  • Cypher-to-Text    │
          │                    └──────────────────────┘
          │                              │
          ▼                              ▼
┌──────────────────────────────────────────────────────┐
│              Neo4j Knowledge Graph                   │
│  All nodes & relationships have 'source' property    │
└──────────────────────────────────────────────────────┘
```

### Data Flow

1. **Ingestion Phase**:
   - MySQL → Employees, Projects, IS_MANAGER_OF relationships
   - JSON → Tasks, PART_OF, ASSIGNED_TO relationships
   - TXT → Gemini extracts Meetings, Concerns, ATTENDED, RAISED, ABOUT_TASK relationships

2. **Query Phase**:
   - User asks question → Gemini generates Cypher → Execute against Neo4j
   - Extract sources from results → Gemini generates natural language answer
   - Display answer + sources + graph visualization

### Source Tracking

Every entity and relationship has a `source` property:

**Structured Data Sources:**
- `mysql/employees`
- `mysql/projects`
- `mysql/project_managers`

**Semi-Structured Sources:**
- `data/tasks.json`

**Unstructured Sources:**
- `data/meeting_notes_2025-11-04.txt`
- (any other `.txt` files in `data/`)

## 📊 Sample Data Overview

### Employees (8 total)
- Bob Smith (101) - Legal
- Jane Doe (102) - Engineering ⭐ Manages P-ALPHA
- Mark Wilson (103) - Engineering
- Sarah Johnson (104) - Product ⭐ Manages P-GAMMA and P-DELTA
- Michael Chen (105) - Engineering
- Emily Rodriguez (106) - Legal
- David Kim (107) - Product
- Lisa Anderson (108) - Engineering

### Projects (4 total)
- P-ALPHA (Project Alpha) - on-track
- P-PHOENIX (Project Phoenix) - at-risk
- P-GAMMA (Project Gamma) - on-track
- P-DELTA (Project Delta) - completed

### Tasks (8 total)
- 3 tasks for P-ALPHA (A-101, A-102, A-103)
- 2 tasks for P-PHOENIX (P-101, P-102)
- 2 tasks for P-GAMMA (G-101, G-102)

### Meetings & Concerns
- Meeting on 2025-11-04 about Project Alpha
- Timeline concern raised by Jane Doe about task A-102
- Resourcing concern raised by Bob Smith about task P-101

## 🛠️ Customization

### Adding New Data Sources

**MySQL:**
1. Add tables to `sql_setup.sql`
2. Update `ingest_mysql_data()` in `app.py`
3. Add new `session.run()` calls to create nodes/relationships

**JSON Files:**
1. Add JSON files to `data/` directory
2. Update `ingest_json_data()` to handle new schema
3. Ensure all nodes/relationships get `source` property

**TXT Files:**
1. Add `.txt` files to `data/` directory
2. Update the extraction prompt in `extract_entities_with_llm()` to recognize new entity types
3. System will automatically process all `.txt` files

### Modifying the Graph Schema

Edit the Cypher queries in these functions:
- `ingest_mysql_data()` - Structured data nodes/relationships
- `ingest_json_data()` - Semi-structured data nodes/relationships
- `extract_entities_with_llm()` - AI extraction prompt for unstructured data

### Customizing the UI

Edit `main()` function in `app.py`:
- Change page title, layout, or theme
- Add new sections or input controls
- Modify visualization settings

## 📝 Development Notes

### Tech Stack
- **Frontend**: Streamlit 1.29.0
- **Databases**: MySQL 8.0, Neo4j 5.13
- **AI**: Google Gemini 1.5 Flash
- **Visualization**: PyVis + NetworkX
- **Language**: Python 3.9+

### Key Files
- `app.py` - Main application (ingestion + query engine)
- `requirements.txt` - Python dependencies
- `docker-compose.yml` - Database infrastructure
- `.env` - Configuration (not in git)
- `sql_setup.sql` - MySQL schema and sample data
- `data/` - JSON and TXT source files

## 🔒 Security Notes

- **Never commit `.env` to version control** (it contains API keys)
- Change default passwords in production environments
- The default Neo4j password is `password` - change it for production
- Gemini API keys should be kept secret and rotated regularly

## 📚 Additional Resources

- [Neo4j Documentation](https://neo4j.com/docs/)
- [Streamlit Documentation](https://docs.streamlit.io/)
- [Google Gemini API](https://ai.google.dev/docs)
- [Cypher Query Language Guide](https://neo4j.com/docs/cypher-manual/current/)

## 🤝 Contributing

This is a Proof of Concept project. To extend it:

1. Fork the repository
2. Create a feature branch
3. Test with sample data
4. Submit a pull request

## 📄 License

This project is provided as-is for educational and demonstration purposes.

## ✨ Credits

Built with:
- Neo4j for graph database
- MySQL for relational data
- Google Gemini for AI-powered extraction and query translation
- Streamlit for the user interface
- PyVis for graph visualization

---

**Happy Knowledge Graphing! 🚀**
