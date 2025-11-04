#!/usr/bin/env python3
"""
Setup Verification Script for Cognitive Knowledge Fabric PoC
Run this script to verify all components are properly configured.
"""

import os
import sys
from pathlib import Path

def check_env_file():
    """Check if .env file exists and has required variables."""
    print("1. Checking .env file...")
    env_path = Path(".env")

    if not env_path.exists():
        print("   ❌ .env file not found!")
        print("   → Run: cp .env.example .env")
        return False

    with open(env_path, 'r') as f:
        content = f.read()

    required_vars = [
        'POSTGRES_HOST',
        'POSTGRES_DB',
        'NEO4J_URI',
        'GEMINI_API_KEY'
    ]

    missing_vars = []
    for var in required_vars:
        if var not in content:
            missing_vars.append(var)
        elif var == 'GEMINI_API_KEY' and 'your_gemini_api_key_here' in content:
            print(f"   ⚠️  {var} needs to be updated with actual API key")

    if missing_vars:
        print(f"   ❌ Missing variables: {', '.join(missing_vars)}")
        return False

    print("   ✅ .env file exists with required variables")
    return True


def check_data_files():
    """Check if data files exist."""
    print("\n2. Checking data files...")
    data_dir = Path("data")

    if not data_dir.exists():
        print("   ❌ data/ directory not found!")
        return False

    required_files = [
        "data/tasks.json",
        "data/meeting_notes_2025-11-04.txt"
    ]

    all_exist = True
    for file_path in required_files:
        if Path(file_path).exists():
            print(f"   ✅ {file_path} found")
        else:
            print(f"   ❌ {file_path} not found!")
            all_exist = False

    return all_exist


def check_docker():
    """Check if Docker is running and containers are up."""
    print("\n3. Checking Docker containers...")

    try:
        import subprocess
        result = subprocess.run(['docker', 'ps'], capture_output=True, text=True)

        if result.returncode != 0:
            print("   ❌ Docker is not running or not accessible")
            print("   → Make sure Docker Desktop is running")
            return False

        output = result.stdout

        mysql_running = 'ekg_mysql' in output
        neo4j_running = 'ekg_neo4j' in output

        if mysql_running:
            print("   ✅ MySQL container is running")
        else:
            print("   ❌ MySQL container not running")
            print("   → Run: docker-compose up -d")

        if neo4j_running:
            print("   ✅ Neo4j container is running")
        else:
            print("   ❌ Neo4j container not running")
            print("   → Run: docker-compose up -d")

        return mysql_running and neo4j_running

    except FileNotFoundError:
        print("   ❌ Docker command not found")
        print("   → Install Docker Desktop")
        return False


def check_python_packages():
    """Check if required Python packages are installed."""
    print("\n4. Checking Python packages...")

    required_packages = [
        'streamlit',
        'mysql.connector',
        'neo4j',
        'google.generativeai',
        'pyvis',
        'dotenv'
    ]

    all_installed = True
    for package in required_packages:
        try:
            __import__(package.replace('-', '_').split('.')[0])
            print(f"   ✅ {package} installed")
        except ImportError:
            print(f"   ❌ {package} not installed")
            all_installed = False

    if not all_installed:
        print("\n   → Run: pip install -r requirements.txt")

    return all_installed


def check_database_connections():
    """Check if databases are accessible."""
    print("\n5. Checking database connections...")

    # Check MySQL
    try:
        import mysql.connector
        from dotenv import load_dotenv
        load_dotenv()

        conn = mysql.connector.connect(
            host=os.getenv('MYSQL_HOST', 'localhost'),
            database=os.getenv('MYSQL_DB', 'ekg_db'),
            user=os.getenv('MYSQL_USER', 'root'),
            password=os.getenv('MYSQL_PASSWORD', 'mysql'),
            port=os.getenv('MYSQL_PORT', '3306')
        )
        conn.close()
        print("   ✅ MySQL connection successful")
        mysql_ok = True
    except Exception as e:
        print(f"   ❌ MySQL connection failed: {str(e)}")
        print("   → Make sure MySQL container is running")
        print("   → Run sql_setup.sql script to initialize database")
        mysql_ok = False

    # Check Neo4j
    try:
        from neo4j import GraphDatabase
        from dotenv import load_dotenv
        load_dotenv()

        driver = GraphDatabase.driver(
            os.getenv('NEO4J_URI', 'bolt://localhost:7687'),
            auth=(
                os.getenv('NEO4J_USER', 'neo4j'),
                os.getenv('NEO4J_PASSWORD', 'password')
            )
        )
        driver.verify_connectivity()
        driver.close()
        print("   ✅ Neo4j connection successful")
        neo4j_ok = True
    except Exception as e:
        print(f"   ❌ Neo4j connection failed: {str(e)}")
        print("   → Make sure Neo4j container is running")
        print("   → Check credentials in .env file")
        neo4j_ok = False

    return mysql_ok and neo4j_ok


def main():
    """Run all verification checks."""
    print("=" * 60)
    print("Cognitive Knowledge Fabric PoC - Setup Verification")
    print("=" * 60)

    checks = [
        check_env_file(),
        check_data_files(),
        check_docker(),
        check_python_packages(),
        check_database_connections()
    ]

    print("\n" + "=" * 60)
    if all(checks):
        print("✅ All checks passed! You're ready to run the application.")
        print("\nNext step: streamlit run app.py")
    else:
        print("❌ Some checks failed. Please fix the issues above.")
        print("\nRefer to README.md for detailed setup instructions.")
    print("=" * 60)


if __name__ == "__main__":
    main()
