import pandas as pd
import numpy as np
import json
import io

def test_nan_handling():
    # Create a DataFrame with NaNs
    data = {
        'A': [1.0, 2.0, np.nan],
        'B': ['x', None, 'z'], # None in object column usually becomes None or NaN depending on creation
        'C': [np.nan, np.nan, np.nan]
    }
    df = pd.DataFrame(data)
    print("Original DataFrame:")
    print(df)
    print("\nTypes:")
    print(df.dtypes)
    
    # Apply the logic from processor.py
    processed = df.where(pd.notnull(df), None)
    
    print("\nProcessed DataFrame:")
    print(processed)
    
    # Convert to list of dicts
    records = processed.to_dict(orient='records')
    print("\nRecords:")
    print(records)
    
    # Check for NaN
    found_nan = False
    for r in records:
        for k, v in r.items():
            if isinstance(v, float) and np.isnan(v):
                print(f"FAIL: Found NaN in column {k}: {v}")
                found_nan = True
    
    if not found_nan:
        print("\nPASS: No NaNs found in records (they are likely None).")
        
    # Test JSON serialization (Postgres behavior simulation)
    try:
        json_output = json.dumps(records)
        print("\nJSON Output:")
        print(json_output)
    except Exception as e:
        print(f"\nJSON Serialization Error: {e}")

if __name__ == "__main__":
    test_nan_handling()
