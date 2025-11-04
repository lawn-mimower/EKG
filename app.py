"""
Cognitive Knowledge Fabric PoC (v2)
A truth-grounded knowledge graph system that ingests multi-source data
and enables natural language querying with full source provenance.
"""

import streamlit as st
import mysql.connector
from neo4j import GraphDatabase
import google.generativeai as genai
import json
import os
from pathlib import Path
from pyvis.network import Network
import tempfile
from dotenv import load_dotenv
from typing import List, Dict, Any, Tuple
import re

# Load environment variables
load_dotenv()

# Configuration
MYSQL_CONFIG = {
    'host': os.getenv('MYSQL_HOST', '127.0.0.1'),
    'database': os.getenv('MYSQL_DB', 'ekg_db'),
    'user': os.getenv('MYSQL_USER', 'root'),
    'password': os.getenv('MYSQL_PASSWORD', 'mysql'),
    'port': int(os.getenv('MYSQL_PORT', '3306'))
}

NEO4J_CONFIG = {
    'uri': os.getenv('NEO4J_URI', 'bolt://localhost:7687'),
    'user': os.getenv('NEO4J_USER', 'neo4j'),
    'password': os.getenv('NEO4J_PASSWORD', 'password')
}

GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

# Configure Gemini
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)


# ============================================================================
# DATABASE CONNECTION UTILITIES
# ============================================================================

def get_mysql_connection():
    """Create and return MySQL connection."""
    try:
        # Add auth_plugin to ensure compatibility with MySQL 8.0
        config = MYSQL_CONFIG.copy()
        config['auth_plugin'] = 'mysql_native_password'
        conn = mysql.connector.connect(**config)
        return conn
    except Exception as e:
        st.error(f"Failed to connect to MySQL: {str(e)}")
        return None


def get_neo4j_driver():
    """Create and return Neo4j driver."""
    try:
        driver = GraphDatabase.driver(
            NEO4J_CONFIG['uri'],
            auth=(NEO4J_CONFIG['user'], NEO4J_CONFIG['password'])
        )
        return driver
    except Exception as e:
        st.error(f"Failed to connect to Neo4j: {str(e)}")
        return None


# ============================================================================
# COMPONENT 2: INGESTION PIPELINE
# ============================================================================

def clear_neo4j_database(driver):
    """Clear all nodes and relationships from Neo4j."""
    with driver.session() as session:
        session.run("MATCH (n) DETACH DELETE n")
    st.info("Neo4j database cleared.")


def ingest_mysql_data(driver):
    """
    Ingest structured data from MySQL into Neo4j.
    Creates Employee and Project nodes, and IS_MANAGER_OF relationships.
    All nodes and relationships include source properties for provenance.
    """
    conn = get_mysql_connection()
    if not conn:
        st.error("Cannot ingest MySQL data - connection failed.")
        return

    cursor = conn.cursor()

    with driver.session() as session:
        # Ingest Employees
        cursor.execute("SELECT emp_id, emp_name, gender, department FROM employees")
        employees = cursor.fetchall()

        for emp_id, name, gender, department in employees:
            session.run("""
                MERGE (e:Employee {emp_id: $emp_id})
                SET e.name = $name,
                    e.gender = $gender,
                    e.department = $department,
                    e.source = 'mysql/employees'
            """, emp_id=emp_id, name=name, gender=gender, department=department)

        st.success(f"Ingested {len(employees)} employees from MySQL.")

        # Ingest Projects
        cursor.execute("SELECT project_id, project_name, status FROM projects")
        projects = cursor.fetchall()

        for project_id, project_name, status in projects:
            session.run("""
                MERGE (p:Project {project_id: $project_id})
                SET p.name = $project_name,
                    p.status = $status,
                    p.source = 'mysql/projects'
            """, project_id=project_id, project_name=project_name, status=status)

        st.success(f"Ingested {len(projects)} projects from MySQL.")

        # Ingest Project Manager Relationships
        cursor.execute("""
            SELECT project_id, manager_emp_id
            FROM project_managers
        """)
        assignments = cursor.fetchall()

        for project_id, manager_emp_id in assignments:
            session.run("""
                MATCH (e:Employee {emp_id: $emp_id})
                MATCH (p:Project {project_id: $project_id})
                MERGE (e)-[r:IS_MANAGER_OF]->(p)
                SET r.source = 'mysql/project_managers'
            """, emp_id=manager_emp_id, project_id=project_id)

        st.success(f"Created {len(assignments)} IS_MANAGER_OF relationships.")

    cursor.close()
    conn.close()


def ingest_json_data(driver):
    """
    Ingest semi-structured data from JSON files.
    Creates Task nodes and PART_OF, ASSIGNED_TO relationships.
    """
    json_path = Path("data/tasks.json")

    if not json_path.exists():
        st.warning(f"JSON file not found: {json_path}")
        return

    with open(json_path, 'r') as f:
        tasks_data = json.load(f)

    with driver.session() as session:
        task_count = 0
        for project_entry in tasks_data:
            project_id = project_entry['project_id']
            tasks = project_entry['tasks']

            for task in tasks:
                task_id = task['task_id']
                task_name = task['task_name']
                assigned_to = task['assigned_to_emp_id']

                # Create Task node
                session.run("""
                    MERGE (t:Task {task_id: $task_id})
                    SET t.name = $task_name,
                        t.source = 'data/tasks.json'
                """, task_id=task_id, task_name=task_name)

                # Create PART_OF relationship to Project
                session.run("""
                    MATCH (t:Task {task_id: $task_id})
                    MATCH (p:Project {project_id: $project_id})
                    MERGE (t)-[r:PART_OF]->(p)
                    SET r.source = 'data/tasks.json'
                """, task_id=task_id, project_id=project_id)

                # Create ASSIGNED_TO relationship from Task to Employee
                session.run("""
                    MATCH (t:Task {task_id: $task_id})
                    MATCH (e:Employee {emp_id: $emp_id})
                    MERGE (t)-[r:ASSIGNED_TO]->(e)
                    SET r.source = 'data/tasks.json'
                """, task_id=task_id, emp_id=assigned_to)

                task_count += 1

        st.success(f"Ingested {task_count} tasks from JSON.")


def extract_entities_with_llm(text_content: str, source_filename: str) -> Dict[str, Any]:
    """
    Use Gemini to extract entities and relationships from unstructured text.
    Returns a dictionary with 'entities' and 'relationships' lists.
    """
    if not GEMINI_API_KEY:
        st.error("Gemini API key not configured. Cannot extract entities from text.")
        return {"entities": [], "relationships": []}

    prompt = f"""You are a data extraction expert. Given the following text, extract all entities and relationships according to the provided schema.
The source of this text is: {source_filename}
Use this source value for the 'source' property of all nodes and relationships you extract. Match entities using the provided IDs where possible.

TEXT:
\"\"\"
{text_content}
\"\"\"

SCHEMA & OUTPUT FORMAT:
Return a single JSON object with no additional text or markdown formatting.
{{
  "entities": [
    {{"type": "Meeting", "id": "meeting_2025-11-04", "date": "2025-11-04", "source": "{source_filename}"}},
    {{"type": "Concern", "text": "unrealistic timeline for task A-102", "concern_type": "Timeline", "source": "{source_filename}"}},
    {{"type": "Concern", "text": "legal team understaffed for task P-101", "concern_type": "Resourcing", "source": "{source_filename}"}}
  ],
  "relationships": [
    {{"from_type": "Employee", "from_id": 102, "relation": "ATTENDED", "to_type": "Meeting", "to_id": "meeting_2025-11-04", "source": "{source_filename}"}},
    {{"from_type": "Employee", "from_id": 101, "relation": "ATTENDED", "to_type": "Meeting", "to_id": "meeting_2025-11-04", "source": "{source_filename}"}},
    {{"from_type": "Employee", "from_id": 103, "relation": "ATTENDED", "to_type": "Meeting", "to_id": "meeting_2025-11-04", "source": "{source_filename}"}},
    {{"from_type": "Employee", "from_id": 102, "relation": "RAISED", "to_type": "Concern", "to_text": "unrealistic timeline for task A-102", "source": "{source_filename}"}},
    {{"from_type": "Concern", "from_text": "unrealistic timeline for task A-102", "relation": "SURFACED_IN", "to_type": "Meeting", "to_id": "meeting_2025-11-04", "source": "{source_filename}"}},
    {{"from_type": "Concern", "from_text": "unrealistic timeline for task A-102", "relation": "ABOUT_TASK", "to_type": "Task", "to_id": "A-102", "source": "{source_filename}"}},
    {{"from_type": "Employee", "from_id": 101, "relation": "RAISED", "to_type": "Concern", "to_text": "legal team understaffed for task P-101", "source": "{source_filename}"}},
    {{"from_type": "Concern", "from_text": "legal team understaffed for task P-101", "relation": "SURFACED_IN", "to_type": "Meeting", "to_id": "meeting_2025-11-04", "source": "{source_filename}"}},
    {{"from_type": "Concern", "from_text": "legal team understaffed for task P-101", "relation": "ABOUT_TASK", "to_type": "Task", "to_id": "P-101", "source": "{source_filename}"}}
  ]
}}

IMPORTANT RULES:
1. Extract Meeting entities with their date
2. Extract Concern entities with their text and concern_type (Timeline, Resourcing, etc.)
3. Create ATTENDED relationships between Employees and Meetings
4. Create RAISED relationships between Employees and Concerns
5. Create SURFACED_IN relationships between Concerns and Meetings
6. Create ABOUT_TASK relationships between Concerns and Tasks (match task_id from text)
7. Always use the exact source filename provided: {source_filename}
8. Match Employee entities by emp_id when mentioned in text
9. Match Task entities by task_id when mentioned in text
10. Match Project entities by project_id when mentioned in text
11. Return ONLY valid JSON, no markdown code blocks or extra text

Return the JSON now:"""

    try:
        model = genai.GenerativeModel('gemini-2.5-flash')
        response = model.generate_content(prompt)

        # Clean the response text to extract JSON
        response_text = response.text.strip()

        # Remove markdown code blocks if present
        if response_text.startswith('```'):
            response_text = re.sub(r'^```json?\s*', '', response_text)
            response_text = re.sub(r'\s*```$', '', response_text)

        # Parse JSON
        extracted_data = json.loads(response_text)
        return extracted_data

    except json.JSONDecodeError as e:
        st.error(f"Failed to parse LLM response as JSON: {str(e)}")
        st.text(f"Response was: {response.text[:500]}")
        return {"entities": [], "relationships": []}
    except Exception as e:
        st.error(f"LLM extraction failed: {str(e)}")
        return {"entities": [], "relationships": []}


def ingest_txt_data(driver):
    """
    Ingest unstructured data from TXT files using LLM extraction.
    Creates Meeting, Concern nodes and various relationships.
    """
    data_dir = Path("data")

    if not data_dir.exists():
        st.warning("data/ directory not found.")
        return

    txt_files = list(data_dir.glob("*.txt"))

    if not txt_files:
        st.warning("No .txt files found in data/ directory.")
        return

    for txt_file in txt_files:
        st.info(f"Processing {txt_file.name}...")

        with open(txt_file, 'r') as f:
            text_content = f.read()

        # Extract entities and relationships using LLM
        extracted_data = extract_entities_with_llm(text_content, f"data/{txt_file.name}")

        with driver.session() as session:
            # Create entity nodes
            for entity in extracted_data.get('entities', []):
                entity_type = entity['type']
                source = entity['source']

                if entity_type == "Meeting":
                    session.run("""
                        MERGE (m:Meeting {id: $id})
                        SET m.date = $date,
                            m.source = $source
                    """, id=entity['id'], date=entity.get('date', ''), source=source)

                elif entity_type == "Concern":
                    session.run("""
                        CREATE (c:Concern)
                        SET c.text = $text,
                            c.concern_type = $concern_type,
                            c.source = $source
                    """, text=entity['text'], concern_type=entity.get('concern_type', ''), source=source)

            # Create relationships
            for rel in extracted_data.get('relationships', []):
                from_type = rel['from_type']
                to_type = rel['to_type']
                relation = rel['relation']
                source = rel['source']

                # Build Cypher query based on relationship type
                if 'from_id' in rel and 'to_id' in rel:
                    # Both nodes have IDs
                    cypher = f"""
                        MATCH (a:{from_type} {{{get_id_property(from_type)}: $from_id}})
                        MATCH (b:{to_type} {{{get_id_property(to_type)}: $to_id}})
                        MERGE (a)-[r:{relation}]->(b)
                        SET r.source = $source
                    """
                    session.run(cypher, from_id=rel['from_id'], to_id=rel['to_id'], source=source)

                elif 'from_id' in rel and 'to_text' in rel:
                    # From node has ID, To node matched by text
                    cypher = f"""
                        MATCH (a:{from_type} {{{get_id_property(from_type)}: $from_id}})
                        MATCH (b:{to_type} {{text: $to_text}})
                        MERGE (a)-[r:{relation}]->(b)
                        SET r.source = $source
                    """
                    session.run(cypher, from_id=rel['from_id'], to_text=rel['to_text'], source=source)

                elif 'from_text' in rel and 'to_id' in rel:
                    # From node matched by text, To node has ID
                    cypher = f"""
                        MATCH (a:{from_type} {{text: $from_text}})
                        MATCH (b:{to_type} {{{get_id_property(to_type)}: $to_id}})
                        MERGE (a)-[r:{relation}]->(b)
                        SET r.source = $source
                    """
                    session.run(cypher, from_text=rel['from_text'], to_id=rel['to_id'], source=source)

                elif 'from_text' in rel and 'to_text' in rel:
                    # Both nodes matched by text
                    cypher = f"""
                        MATCH (a:{from_type} {{text: $from_text}})
                        MATCH (b:{to_type} {{text: $to_text}})
                        MERGE (a)-[r:{relation}]->(b)
                        SET r.source = $source
                    """
                    session.run(cypher, from_text=rel['from_text'], to_text=rel['to_text'], source=source)

        st.success(f"Processed {txt_file.name}: {len(extracted_data.get('entities', []))} entities, {len(extracted_data.get('relationships', []))} relationships.")


def get_id_property(node_type: str) -> str:
    """Return the ID property name for a given node type."""
    id_map = {
        'Employee': 'emp_id',
        'Project': 'project_id',
        'Task': 'task_id',
        'Meeting': 'id'
    }
    return id_map.get(node_type, 'id')


def build_ekg():
    """Main function to build the Enterprise Knowledge Graph."""
    driver = get_neo4j_driver()
    if not driver:
        return

    try:
        with st.spinner("Building EKG..."):
            # Step 1: Clear existing data
            clear_neo4j_database(driver)

            # Step 2: Ingest structured data (MySQL)
            st.info("Ingesting MySQL data...")
            ingest_mysql_data(driver)

            # Step 3: Ingest semi-structured data (JSON)
            st.info("Ingesting JSON data...")
            ingest_json_data(driver)

            # Step 4: Ingest unstructured data (TXT with LLM)
            st.info("Ingesting TXT data with LLM extraction...")
            ingest_txt_data(driver)

            st.success("EKG Built Successfully!")

    except Exception as e:
        st.error(f"Error building EKG: {str(e)}")

    finally:
        driver.close()


# ============================================================================
# COMPONENT 3: QUERY ENGINE
# ============================================================================

def get_full_knowledge_graph(driver) -> str:
    """
    Extract the ENTIRE knowledge graph with all nodes and relationships.
    Returns a structured text representation for the LLM.
    """
    with driver.session() as session:
        # Get all nodes with their properties
        nodes_result = session.run("""
            MATCH (n)
            RETURN labels(n) as labels, properties(n) as props, id(n) as node_id
        """)

        nodes_data = []
        for record in nodes_result:
            label = record['labels'][0] if record['labels'] else 'Unknown'
            props = dict(record['props'])
            node_id = record['node_id']
            nodes_data.append({
                'id': node_id,
                'label': label,
                'properties': props
            })

        # Get all relationships with their properties
        rels_result = session.run("""
            MATCH (a)-[r]->(b)
            RETURN id(a) as from_id, labels(a) as from_labels, properties(a) as from_props,
                   type(r) as rel_type, properties(r) as rel_props,
                   id(b) as to_id, labels(b) as to_labels, properties(b) as to_props
        """)

        rels_data = []
        for record in rels_result:
            rels_data.append({
                'from_id': record['from_id'],
                'from_label': record['from_labels'][0] if record['from_labels'] else 'Unknown',
                'from_props': dict(record['from_props']),
                'relationship': record['rel_type'],
                'rel_props': dict(record['rel_props']),
                'to_id': record['to_id'],
                'to_label': record['to_labels'][0] if record['to_labels'] else 'Unknown',
                'to_props': dict(record['to_props'])
            })

        # Format as readable text for LLM
        kg_text = "=== COMPLETE KNOWLEDGE GRAPH ===\n\n"

        kg_text += "NODES:\n"
        for node in nodes_data:
            props_str = ', '.join([f"{k}={v}" for k, v in node['properties'].items()])
            kg_text += f"  [{node['id']}] ({node['label']}) {{ {props_str} }}\n"

        kg_text += "\nRELATIONSHIPS:\n"
        for rel in rels_data:
            from_name = rel['from_props'].get('name') or rel['from_props'].get('emp_name') or rel['from_props'].get('project_name') or f"id:{rel['from_id']}"
            to_name = rel['to_props'].get('name') or rel['to_props'].get('emp_name') or rel['to_props'].get('project_name') or rel['to_props'].get('text', '')[:50] or f"id:{rel['to_id']}"

            rel_props_str = ', '.join([f"{k}={v}" for k, v in rel['rel_props'].items()])
            kg_text += f"  ({rel['from_label']}: {from_name})-[{rel['relationship']}]-({rel['to_label']}: {to_name})"
            if rel_props_str:
                kg_text += f" {{ {rel_props_str} }}"
            kg_text += "\n"

        return kg_text


def text_to_cypher(user_question: str, full_kg: str) -> str:
    """
    Convert natural language question to Cypher query using LLM.
    Now uses the FULL knowledge graph for better context.
    Returns the generated Cypher query.
    """
    if not GEMINI_API_KEY:
        st.error("Gemini API key not configured.")
        return ""

    prompt = f"""You are a Neo4j Cypher expert. You have access to the COMPLETE knowledge graph below with ALL nodes and relationships.

{full_kg}

USER QUESTION: {user_question}

CRITICAL REQUIREMENTS:
1. Analyze the ACTUAL data above to understand what exists in the graph
2. Write a Cypher query that returns ONLY the nodes and relationships relevant to answering the question
3. The query MUST collect all source properties from nodes and relationships involved in the answer
4. Use COLLECT(DISTINCT ...) to gather sources into 'all_sources'
5. Match on actual property values you see in the data (names, IDs, dates, etc.)

IMPORTANT:
- Look at the actual node properties to find correct names, IDs, and values
- Pay attention to relationship types that actually exist
- Use case-insensitive matching where appropriate (e.g., toLower())
- For Project names, look for both 'name' and 'project_name' properties

EXAMPLE OUTPUT FORMAT:
MATCH (relevant nodes and relationships)
WHERE (conditions based on actual data)
RETURN (relevant fields),
       COLLECT(DISTINCT node.source) + COLLECT(DISTINCT rel.source) + ... AS all_sources

Now generate the Cypher query for the user's question. Return ONLY the Cypher query, no explanations or markdown formatting:"""

    try:
        model = genai.GenerativeModel('gemini-2.5-flash')
        response = model.generate_content(prompt)

        # Clean the response
        cypher_query = response.text.strip()

        # Remove markdown code blocks if present
        if cypher_query.startswith('```'):
            cypher_query = re.sub(r'^```cypher?\s*', '', cypher_query)
            cypher_query = re.sub(r'\s*```$', '', cypher_query)

        return cypher_query.strip()

    except Exception as e:
        st.error(f"Failed to generate Cypher query: {str(e)}")
        return ""


def execute_cypher(driver, cypher_query: str) -> List[Dict[str, Any]]:
    """
    Execute Cypher query and return results as list of dictionaries.
    """
    try:
        with driver.session() as session:
            result = session.run(cypher_query)
            records = [dict(record) for record in result]
            return records
    except Exception as e:
        st.error(f"Failed to execute Cypher query: {str(e)}")
        st.code(cypher_query, language='cypher')
        return []


def extract_sources(query_results: List[Dict[str, Any]]) -> List[str]:
    """
    Extract and deduplicate all source values from query results.
    Looks for 'all_sources' field or any field ending with '_source'.
    """
    sources = set()

    for record in query_results:
        for key, value in record.items():
            if key == 'all_sources' and isinstance(value, list):
                sources.update(value)
            elif key.endswith('_source') and value:
                sources.add(value)
            elif isinstance(value, str) and ('postgresql/' in value or 'data/' in value):
                sources.add(value)

    # Remove None values and return sorted list
    return sorted([s for s in sources if s])


def cypher_to_text(user_question: str, query_results: List[Dict[str, Any]], sources: List[str]) -> str:
    """
    Convert Cypher query results to natural language answer using LLM.
    Includes source citations.
    """
    if not GEMINI_API_KEY:
        st.error("Gemini API key not configured.")
        return "Unable to generate answer without API key."

    # Convert results to JSON string
    results_json = json.dumps(query_results, indent=2)
    sources_str = '\n'.join([f"- {s}" for s in sources])

    prompt = f"""You are a business analyst. A user asked a question about their organization's data, and we've queried the knowledge graph to find the answer.

USER QUESTION: {user_question}

QUERY RESULTS (JSON):
{results_json}

DATA SOURCES:
{sources_str}

Your task is to:
1. Analyze the query results
2. Formulate a clear, concise natural language answer to the user's question
3. MUST include a "Sources:" section at the end listing all the data sources

Format your answer like this:
[Your natural language answer here, 2-3 sentences maximum]

Sources:
- [source 1]
- [source 2]
- [source 3]

Be professional and concise. If the query returned no results, say so clearly.

Generate the answer now:"""

    try:
        model = genai.GenerativeModel('gemini-2.5-pro')
        response = model.generate_content(prompt)
        return response.text.strip()

    except Exception as e:
        st.error(f"Failed to generate natural language answer: {str(e)}")
        return f"Raw results: {results_json}\n\nSources:\n{sources_str}"


def visualize_graph(driver, cypher_query: str) -> str:
    """
    Create interactive graph visualization using PyVis.
    Returns path to HTML file.
    """
    try:
        # Modify query to return paths for visualization
        viz_query = cypher_query

        # If query doesn't use MATCH with path, try to extract a simple visualization
        with driver.session() as session:
            result = session.run(viz_query)
            records = list(result)

        # Create PyVis network with better physics and styling
        net = Network(
            height='600px',
            width='100%',
            bgcolor='#1a1a1a',
            font_color='white',
            notebook=False
        )

        # Configure physics for better layout
        net.set_options("""
        {
          "physics": {
            "barnesHut": {
              "gravitationalConstant": -8000,
              "centralGravity": 0.3,
              "springLength": 150,
              "springConstant": 0.04,
              "damping": 0.09,
              "avoidOverlap": 0.1
            },
            "minVelocity": 0.75,
            "solver": "barnesHut"
          },
          "nodes": {
            "font": {
              "size": 16,
              "color": "white"
            },
            "size": 25,
            "borderWidth": 2,
            "shadow": true
          },
          "edges": {
            "width": 2,
            "color": {
              "color": "#848484",
              "highlight": "#ffa500"
            },
            "smooth": {
              "type": "continuous"
            },
            "arrows": {
              "to": {
                "enabled": true,
                "scaleFactor": 1
              }
            },
            "font": {
              "size": 12,
              "align": "middle",
              "color": "white",
              "background": "rgba(0,0,0,0.7)"
            },
            "shadow": true
          }
        }
        """)

        # Track added nodes to avoid duplicates
        added_nodes = set()

        # Try to extract nodes and relationships from results
        with driver.session() as session:
            # Run a query to get nodes and relationships involved in the answer
            # This is a simplified approach - get all nodes mentioned in results

            # For better visualization, we'll run a simpler query to get the subgraph
            simple_query = """
            MATCH (n)
            OPTIONAL MATCH (n)-[r]->(m)
            RETURN n, r, m
            LIMIT 100
            """

            result = session.run(simple_query)

            for record in result:
                node = record.get('n')
                rel = record.get('r')
                target = record.get('m')

                if node:
                    node_id = id(node)
                    if node_id not in added_nodes:
                        labels = list(node.labels)
                        node_type = labels[0] if labels else 'Unknown'
                        node_props = dict(node)

                        # Create a better display label
                        display_label = node_type
                        if 'name' in node_props:
                            display_label = node_props['name']
                        elif 'emp_name' in node_props:
                            display_label = node_props['emp_name']
                        elif 'project_name' in node_props:
                            display_label = node_props['project_name']
                        elif 'task_name' in node_props:
                            display_label = node_props['task_name']

                        # Get node title with all properties
                        title = f"<b>{node_type}</b><br>"
                        for key, value in node_props.items():
                            if key != 'source':
                                title += f"{key}: {value}<br>"
                        title += f"<i>Source: {node_props.get('source', 'N/A')}</i>"

                        net.add_node(
                            node_id,
                            label=display_label,
                            title=title,
                            color=get_node_color(node_type),
                            size=30
                        )
                        added_nodes.add(node_id)

                if rel and target:
                    target_id = id(target)
                    if target_id not in added_nodes:
                        labels = list(target.labels)
                        target_type = labels[0] if labels else 'Unknown'
                        target_props = dict(target)

                        # Create a better display label
                        display_label = target_type
                        if 'name' in target_props:
                            display_label = target_props['name']
                        elif 'emp_name' in target_props:
                            display_label = target_props['emp_name']
                        elif 'project_name' in target_props:
                            display_label = target_props['project_name']
                        elif 'task_name' in target_props:
                            display_label = target_props['task_name']

                        title = f"<b>{target_type}</b><br>"
                        for key, value in target_props.items():
                            if key != 'source':
                                title += f"{key}: {value}<br>"
                        title += f"<i>Source: {target_props.get('source', 'N/A')}</i>"

                        net.add_node(
                            target_id,
                            label=display_label,
                            title=title,
                            color=get_node_color(target_type),
                            size=30
                        )
                        added_nodes.add(target_id)

                    rel_type = type(rel).__name__
                    rel_props = dict(rel)
                    edge_title = f"<b>{rel_type}</b><br>Source: {rel_props.get('source', 'N/A')}"
                    net.add_edge(
                        node_id,
                        target_id,
                        label=rel_type,
                        title=edge_title,
                        width=2
                    )

        # Save to temporary file
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.html') as f:
            net.save_graph(f.name)
            return f.name

    except Exception as e:
        st.error(f"Failed to create visualization: {str(e)}")
        return None


def get_node_color(label: str) -> str:
    """Return color for node based on its label."""
    color_map = {
        'Employee': '#FF6B6B',
        'Project': '#4ECDC4',
        'Task': '#45B7D1',
        'Meeting': '#FFA07A',
        'Concern': '#FFD93D'
    }
    return color_map.get(label, '#95E1D3')


def ask_question(user_question: str):
    """
    Main function to handle natural language question answering.
    Implements the Text-to-Cypher-to-Text pipeline with source extraction.
    """
    driver = get_neo4j_driver()
    if not driver:
        return

    try:
        # Step 1: Get FULL knowledge graph
        with st.spinner("Loading complete knowledge graph..."):
            full_kg = get_full_knowledge_graph(driver)
            st.text("✅ Full knowledge graph loaded with all nodes and relationships")

        # Step 2: Text-to-Cypher (with full KG context)
        with st.spinner("Generating Cypher query with full graph context..."):
            cypher_query = text_to_cypher(user_question, full_kg)
            if not cypher_query:
                st.error("Failed to generate Cypher query.")
                return

            st.code(cypher_query, language='cypher')

        # Step 3: Execute query
        with st.spinner("Executing query..."):
            query_results = execute_cypher(driver, cypher_query)
            if not query_results:
                st.warning("Query returned no results.")
                return

            st.json(query_results)

        # Step 4: Extract sources
        sources = extract_sources(query_results)
        st.info(f"Found {len(sources)} source(s)")

        # Step 5: Cypher-to-Text
        with st.spinner("Generating natural language answer..."):
            nl_answer = cypher_to_text(user_question, query_results, sources)

            # Display answer
            st.session_state['answer'] = nl_answer

        # Step 6: Visualize
        with st.spinner("Creating graph visualization..."):
            viz_path = visualize_graph(driver, cypher_query)
            if viz_path:
                st.session_state['viz_path'] = viz_path

    except Exception as e:
        st.error(f"Error processing question: {str(e)}")

    finally:
        driver.close()


# ============================================================================
# COMPONENT 1: STREAMLIT UI
# ============================================================================

def main():
    """Main Streamlit application."""
    st.set_page_config(
        page_title="Cognitive Knowledge Fabric PoC (v2)",
        page_icon="🧠",
        layout="wide"
    )

    st.title("🧠 Cognitive Knowledge Fabric PoC (v2)")
    st.markdown("""
    A truth-grounded knowledge graph system that ingests multi-source data and enables
    natural language querying with full source provenance.
    """)

    # Initialize session state
    if 'answer' not in st.session_state:
        st.session_state['answer'] = None
    if 'viz_path' not in st.session_state:
        st.session_state['viz_path'] = None

    # Section 1: Build EKG
    st.header("1️⃣ Build Knowledge Graph")
    st.markdown("Ingest data from MySQL, JSON files, and TXT files (with LLM extraction)")

    if st.button("🔨 Build EKG", type="primary"):
        build_ekg()

    st.divider()

    # Section 2: Ask Questions
    st.header("2️⃣ Ask Questions")
    st.markdown("Query the knowledge graph using natural language")

    user_question = st.text_area(
        "Enter your question:",
        placeholder="e.g., What concerns were raised by Jane Doe?\nWhich female employee manages the most projects?",
        height=100
    )

    if st.button("🔍 Ask", type="primary"):
        if user_question.strip():
            ask_question(user_question)
        else:
            st.warning("Please enter a question.")

    st.divider()

    # Section 3: Output Areas
    col1, col2 = st.columns(2)

    with col1:
        st.header("📝 Answer")
        answer_container = st.container()

        with answer_container:
            if st.session_state['answer']:
                st.markdown(st.session_state['answer'])
            else:
                st.info("Answer will appear here after asking a question.")

    with col2:
        st.header("🕸️ Graph Visualization")
        viz_container = st.container()

        with viz_container:
            if st.session_state['viz_path']:
                # Read and display HTML
                with open(st.session_state['viz_path'], 'r') as f:
                    html_content = f.read()
                st.components.v1.html(html_content, height=500, scrolling=True)
            else:
                st.info("Graph visualization will appear here after asking a question.")

    # Footer
    st.divider()
    st.markdown("""
    <div style='text-align: center; color: #666;'>
    <small>Powered by Neo4j, MySQL, and Google Gemini | Built with Streamlit</small>
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
