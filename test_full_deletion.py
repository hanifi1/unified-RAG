import sys
sys.path.insert(0, 'src')
from dotenv import load_dotenv
load_dotenv()
from db import init_db, save_file_metadata, save_file_schema, save_structured_data, save_document_embeddings, delete_file, get_db_connection

# Mock user ID
USER_ID = 987654321

print("Testing Comprehensive Deletion...")
print("=" * 60)

# 1. Initialize DB
try:
    init_db()
except Exception as e:
    print(f"Error initializing DB: {e}")
    sys.exit(1)

# 2. Create a dummy file and populate ALL tables
try:
    print("\n1. Creating file and populating data...")
    file_id = save_file_metadata("test_delete_all.csv", "csv", USER_ID)
    print(f"   ✓ Created file metadata (ID: {file_id})")
    
    # Populate file_schemas
    save_file_schema(file_id, [("Col1", "TEXT")])
    print("   ✓ Populated file_schemas")
    
    # Populate structured_records
    save_structured_data(file_id, [{"Col1": "Value1"}])
    print("   ✓ Populated structured_records")
    
    # Populate document_embeddings (dummy embedding)
    dummy_embedding = [0.1] * 1536
    save_document_embeddings(file_id, ["chunk1"], [dummy_embedding])
    print("   ✓ Populated document_embeddings")

except Exception as e:
    print(f"Error setting up test data: {e}")
    sys.exit(1)

# 3. Verify data exists before deletion
def check_counts(fid):
    conn = get_db_connection()
    cur = conn.cursor()
    counts = {}
    cur.execute("SELECT COUNT(*) FROM file_metadata WHERE id = %s", (fid,))
    counts['metadata'] = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM file_schemas WHERE file_id = %s", (fid,))
    counts['schemas'] = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM structured_records WHERE file_id = %s", (fid,))
    counts['records'] = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM document_embeddings WHERE file_id = %s", (fid,))
    counts['embeddings'] = cur.fetchone()[0]
    conn.close()
    return counts

print("\n2. Verifying data existence BEFORE deletion...")
before_counts = check_counts(file_id)
print(f"   Counts: {before_counts}")
if all(v > 0 for v in before_counts.values()):
    print("   ✓ Data exists in all tables")
else:
    print("   ❌ Data missing in some tables!")
    sys.exit(1)

# 4. Perform Deletion
print(f"\n3. Deleting file ID {file_id}...")
success, msg = delete_file(file_id, USER_ID)
print(f"   Result: {success}, {msg}")

# 5. Verify data is GONE after deletion
print("\n4. Verifying data absence AFTER deletion...")
after_counts = check_counts(file_id)
print(f"   Counts: {after_counts}")

if all(v == 0 for v in after_counts.values()):
    print("\n✅ SUCCESS: All related data was deleted (CASCADE worked).")
else:
    print("\n❌ FAILURE: Some data remains!")
    for table, count in after_counts.items():
        if count > 0:
            print(f"   - {table}: {count} rows remaining")

print("\n" + "=" * 60)
