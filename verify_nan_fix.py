import pandas as pd
import numpy as np
import json

def test_fix():
    data = {
        'A': [1.0, 2.0, np.nan],
        'B': ['x', None, 'z'],
        'C': [np.nan, np.nan, np.nan]
    }
    df = pd.DataFrame(data)
    
    # Proposed fix: replace np.nan with None
    # Note: we need to allow object type for columns
    processed = df.replace({np.nan: None})
    
    print("\nProcessed DataFrame:")
    print(processed)
    
    records = processed.to_dict(orient='records')
    print("\nRecords:")
    print(records)
    
    # Valid JSON test
    print("\nJSON Output:")
    print(json.dumps(records))

if __name__ == "__main__":
    test_fix()
