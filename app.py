import os
import streamlit as st
from dotenv import load_dotenv
import pyodbc
import pandas as pd
from langchain_community.utilities import SQLDatabase
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.chains import create_sql_query_chain

# Load environment variables
load_dotenv()
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")

st.set_page_config(page_title="AZ SQL RAG Streamlit App", layout="wide")
st.markdown("""
<h1 style='text-align: center; color: #4F8BF9; font-family: Arial, sans-serif;'>
    <span style='font-weight: 700;'>AZ SQL RAG</span> <span style='font-size: 22px; font-weight: 400;'>| Chat with your SQL Database</span>
</h1>
<hr style='border: 1px solid #4F8BF9;'>
""", unsafe_allow_html=True)

# Sidebar: Database selection and connection
st.sidebar.header("Database Connection")
st.sidebar.markdown("""
<h3 style='color: #4F8BF9;'>AdventureWorksDW2022 ER Diagram</h3>
""", unsafe_allow_html=True)
# Display ER diagram as a clickable link
er_diagram_url = "https://raw.githubusercontent.com/microsoft/sql-server-samples/master/samples/databases/adventure-works/AdventureWorksDW-ERDiagram.png"
st.sidebar.markdown(f"<a href='{er_diagram_url}' target='_blank' style='color:#4F8BF9;font-weight:600;'>View AdventureWorksDW2022 ER Model</a>", unsafe_allow_html=True)

# List available ODBC drivers
drivers = pyodbc.drivers()
preferred_drivers = ["ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server", "SQL Server Native Client 11.0"]
driver = None
for preferred in preferred_drivers:
    if preferred in drivers:
        driver = preferred
        break
if not driver:
    sql_drivers = [d for d in drivers if 'SQL Server' in d and d != 'SQL Server']
    driver = sql_drivers[0] if sql_drivers else "ODBC Driver 17 for SQL Server"
st.sidebar.write(f"Using ODBC driver: {driver}")

# User input for server and database
server = st.sidebar.text_input("SQL Server Host", value="localhost\\SQLEXPRESS")
database_name = st.sidebar.text_input("Database Name", value="AdventureWorksDW2022")
connect_btn = st.sidebar.button("Connect to Database")

connection_string = (
    f"mssql+pyodbc://{server}/{database_name}"
    f"?driver={driver.replace(' ', '+')}"
    f"&trusted_connection=yes"
)

if "database" not in st.session_state:
    st.session_state.database = None
if "connection_error" not in st.session_state:
    st.session_state.connection_error = None

if connect_btn:
    try:
        st.session_state.database = SQLDatabase.from_uri(connection_string)
        st.sidebar.success(f"Connected to {database_name}")
        tables = st.session_state.database.get_usable_table_names()
        st.sidebar.write(f"Tables: {tables}")
        st.session_state.connection_error = None
    except Exception as e:
        st.session_state.connection_error = str(e)
        st.sidebar.error(f"Connection failed: {st.session_state.connection_error}")

database = st.session_state.database
connection_error = st.session_state.connection_error

# Initialize LLM
llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    temperature=0,
    google_api_key=GOOGLE_API_KEY
)


# Main chat interface
st.subheader("Interact with your database using natural language")
prompt = st.text_area(
    "Type your question for the database (e.g. 'Show total sales by region for 2022'):",
    "Show total sales amount quota for each employee."
)
generate_btn = st.button("Generate SQL Query")
execute_btn = st.button("Execute SQL Query")


if "sql_query" not in st.session_state:
    st.session_state.sql_query = None

# SQL Query Generation
if database and generate_btn:
    try:
        write_query = create_sql_query_chain(llm=llm, db=database)
        response = write_query.invoke({"question": prompt})
        st.session_state.sql_query = response
        st.code(st.session_state.sql_query, language="sql")
        st.session_state.query_error = None
    except Exception as e:
        st.session_state.query_error = str(e)
        st.error(f"SQL generation failed: {st.session_state.query_error}")

# SQL Query Execution
if database and st.session_state.sql_query and execute_btn:
    try:
        df = pd.read_sql(st.session_state.sql_query, database._engine)
        st.title("SQL Query Results")
        st.dataframe(df) # Or st.table(df) for a static table
        # Add download button for CSV if results exist
        if df is not None and not df.empty:
            csv = df.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="Download results as CSV",
                data=csv,
                file_name="query_results.csv",
                mime="text/csv"
            )
    except Exception as e:
        st.error(f"Query execution failed: {str(e)}")
 
# Optionally: Add query validation and answer generation (LangChain tools)
# Uncomment below to add query validation and answer generation
# check_query = QuerySQLCheckerTool(db=database, llm=llm)
# execute_query = QuerySQLDataBaseTool(db=database)
# chain = (
#     write_query
#     | check_query
#     | execute_query
# )
# response = chain.invoke({"question": prompt})
# st.write(response)
