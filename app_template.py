# token_auth_fabric.py
import struct
import pyodbc
import pandas as pd
from azure.identity import ClientSecretCredential  # or DefaultAzureCredential


# constants
SQL_SERVER = "your_server_name_here"
SQL_DATABASE = "your_database_name_here"
TENANT_ID = "your_tenant_id_here"
CLIENT_ID = "your_client_id_here"         # service principal app id
CLIENT_SECRET = "your_client_secret_here"  # service principal secret

# Acquire token for Azure SQL / Fabric SQL endpoint
SCOPE = "your_scope_here"  # typically "https://database.windows.net/.default"

credential = ClientSecretCredential(tenant_id=TENANT_ID, client_id=CLIENT_ID, client_secret=CLIENT_SECRET)
token = credential.get_token(SCOPE).token  # string token (JWT)

# Prepare token in the format ODBC driver expects:
# - token must be encoded as UTF-16-LE bytes
# - preface with 4-byte little-endian length (per MS docs / pyodbc examples)
SQL_COPT_SS_ACCESS_TOKEN = 1256  # ODBC pre-connection attribute value
token_bytes = token.encode("utf-16-le")
token_struct = struct.pack("<I", len(token_bytes)) + token_bytes

conn_str = (
    "Driver={ODBC Driver 18 for SQL Server};"
    f"Server=tcp:{SQL_SERVER},1433;"
    f"Database={SQL_DATABASE};"
    "Encrypt=yes;"
    "TrustServerCertificate=no;"
    # Do NOT include UID/PWD when using a pre-supplied access token
)

# pass the token via attrs_before
conn = pyodbc.connect(conn_str, attrs_before={SQL_COPT_SS_ACCESS_TOKEN: token_struct})
sql = f"SELECT * FROM dim_household;"  # update to your table
df = pd.read_sql_query(sql, conn)
print(df.head())
conn.close()