# Stroke Dataset - ML Training Guide

## Data Structure

### What Gets Exported

Your collected stroke data contains handwritten digit drawings with the following information:

```
ID          → Unique identifier for each drawing
Label       → The digit drawn (10-1009)
Condition   → Writing style:
              0 = Clean (digits clearly separated)
              1 = Slight Overlap (digits touch slightly)
              2 = Strong Overlap (digits overlap significantly)
Points_Count → Number of coordinate points captured
Draw_Time    → Time taken to draw (seconds)
Stroke_Count → Number of strokes (points)
Coordinates → Array of [x, y] points showing the drawing path
Created_At  → Timestamp when drawing was submitted
```

### Total Dataset Size
- **3000 total drawings**
- 1000 unique numbers (10-1009)
- 3 conditions per number = 3000 samples × 3 conditions = 9000 potential maximum
- Currently collecting: ~3000 samples

---

## Exporting Data

### CSV Format
**Best for**: Excel, spreadsheets, basic analysis

**How to download**:
1. Open the Data Viewer in your app
2. Click "📊 CSV (Excel)"
3. File downloads as `stroke_data_YYYYMMDD_HHMMSS.csv`

**Columns**:
```
ID, Label, Condition, Condition_Name, Points_Count, Draw_Time_Sec, 
Stroke_Count, Coordinates_JSON, Created_At
```

**Example row**:
```
1,527,1,Slight Overlap,145,3.2,145,"[[100,50],[102,52],[104,54],...]]","2026-03-10T15:30:45"
```

### JSON Format
**Best for**: Full data analysis, ML pipelines, preserving structure

**How to download**:
1. Open the Data Viewer in your app
2. Click "📋 JSON (Full Data)"
3. File downloads as `stroke_data_YYYYMMDD_HHMMSS.json`

**Structure**:
```json
{
  "total": 125,
  "data": [
    {
      "id": 1,
      "label": 527,
      "status": 1,
      "status_name": "Slight Overlap",
      "coordinates": [[100,50], [102,52], [104,54], ...],
      "coordinates_count": 145,
      "draw_time": 3.2,
      "stroke_count": 145,
      "created_at": "2026-03-10T15:30:45.123456"
    },
    ...
  ]
}
```

---

## Using Data for Machine Learning

### Option 1: Python with Pandas (Easiest)

```python
import pandas as pd
import json
import numpy as np

# Load CSV
df = pd.read_csv('stroke_data_20260310_153045.csv')

# Display basic info
print(f"Total samples: {len(df)}")
print(f"Unique digits: {df['Label'].nunique()}")
print(f"Conditions: {df['Condition'].value_counts()}")

# Load coordinates from JSON string
df['coordinates_array'] = df['Coordinates_JSON'].apply(json.loads)

print(df.head())
```

### Option 2: PyTorch Dataset (For Deep Learning)

```python
import json
import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader
import pandas as pd

class StrokeDataset(Dataset):
    def __init__(self, csv_file, max_points=200):
        self.df = pd.read_csv(csv_file)
        self.max_points = max_points
    
    def __len__(self):
        return len(self.df)
    
    def __getitem__(self, idx):
        row = self.df.iloc[idx]
        
        # Parse coordinates
        coords = json.loads(row['Coordinates_JSON'])
        
        # Pad or truncate to max_points
        if len(coords) < self.max_points:
            coords = coords + [[0, 0]] * (self.max_points - len(coords))
        else:
            coords = coords[:self.max_points]
        
        coords_array = np.array(coords, dtype=np.float32)
        
        # Normalize to 0-1 range (assuming 400x400 canvas)
        coords_array = coords_array / 400.0
        
        return {
            'coordinates': torch.tensor(coords_array),
            'label': torch.tensor(int(row['Label']) % 10),  # 0-9 digit
            'condition': torch.tensor(row['Condition']),    # 0-2
            'draw_time': torch.tensor(row['Draw_Time_Sec'])
        }

# Usage
dataset = StrokeDataset('stroke_data.csv')
dataloader = DataLoader(dataset, batch_size=32, shuffle=True)

for batch in dataloader:
    coords = batch['coordinates']      # (32, 200, 2)
    labels = batch['label']            # (32,)
    conditions = batch['condition']    # (32,)
    print(f"Coordinates shape: {coords.shape}")
    break
```

### Option 3: TensorFlow/Keras

```python
import json
import numpy as np
import pandas as pd
from tensorflow import keras

def load_stroke_data(csv_file, max_points=200):
    df = pd.read_csv(csv_file)
    
    X = []
    y_label = []
    y_condition = []
    
    for idx, row in df.iterrows():
        coords = json.loads(row['Coordinates_JSON'])
        
        # Pad/truncate
        if len(coords) < max_points:
            coords = coords + [[0, 0]] * (max_points - len(coords))
        else:
            coords = coords[:max_points]
        
        # Normalize
        coords = np.array(coords) / 400.0
        
        X.append(coords)
        y_label.append(int(row['Label']) % 10)
        y_condition.append(row['Condition'])
    
    return np.array(X), np.array(y_label), np.array(y_condition)

# Load data
X_train, y_label, y_condition = load_stroke_data('stroke_data.csv')

# Build model
model = keras.Sequential([
    keras.layers.Flatten(input_shape=(200, 2)),
    keras.layers.Dense(128, activation='relu'),
    keras.layers.Dropout(0.2),
    keras.layers.Dense(64, activation='relu'),
    keras.layers.Dense(10, activation='softmax')
])

model.compile(
    optimizer='adam',
    loss='sparse_categorical_crossentropy',
    metrics=['accuracy']
)

# Train
model.fit(X_train, y_label, epochs=10, batch_size=32, validation_split=0.2)
```

### Option 4: Scikit-learn (Traditional ML)

```python
import pandas as pd
import json
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report

# Load data
df = pd.read_csv('stroke_data.csv')

# Feature engineering
def extract_features(coords_json):
    coords = json.loads(coords_json)
    if len(coords) == 0:
        return [0] * 10
    
    coords = np.array(coords)
    
    return [
        len(coords),                      # Number of points
        np.std(coords[:, 0]),            # X variation
        np.std(coords[:, 1]),            # Y variation
        np.max(coords[:, 0]),            # Max X
        np.max(coords[:, 1]),            # Max Y
        np.min(coords[:, 0]),            # Min X
        np.min(coords[:, 1]),            # Min Y
        np.ptp(coords[:, 0]),            # X range
        np.ptp(coords[:, 1]),            # Y range
        np.mean(np.diff(coords, axis=0)) # Average point distance
    ]

X = np.array([extract_features(c) for c in df['Coordinates_JSON']])
y = (df['Label'] % 10).values  # Extract digit 0-9

# Train-test split
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# Scale features
scaler = StandardScaler()
X_train = scaler.fit_transform(X_train)
X_test = scaler.transform(X_test)

# Train model
clf = RandomForestClassifier(n_estimators=100, random_state=42)
clf.fit(X_train, y_train)

# Evaluate
y_pred = clf.predict(X_test)
accuracy = accuracy_score(y_test, y_pred)
print(f"Accuracy: {accuracy:.4f}")
print("\nClassification Report:")
print(classification_report(y_test, y_pred))
```

---

## Feature Engineering Ideas

From the raw stroke data, you can extract:

### Temporal Features
```python
# Time between consecutive points
deltas = np.diff(coords, axis=0)
distances = np.linalg.norm(deltas, axis=1)
avg_speed = np.mean(distances) / draw_time
```

### Spatial Features
```python
# Bounding box
bbox_width = np.max(coords[:, 0]) - np.min(coords[:, 0])
bbox_height = np.max(coords[:, 1]) - np.min(coords[:, 1])
aspect_ratio = bbox_width / (bbox_height + 1e-6)

# Center of mass
center_x = np.mean(coords[:, 0])
center_y = np.mean(coords[:, 1])

# Complexity (curvature)
angles = np.diff(np.arctan2(deltas[:, 1], deltas[:, 0]))
curvature = np.sum(np.abs(angles))
```

### Stroke Features
```python
# Number of strokes (from stroke_count field)
num_strokes = drawing['stroke_count']

# Pressure/density
points_per_unit_time = len(coords) / drawing['draw_time']
```

---

## Database Direct Access

### Connect directly to PostgreSQL (Advanced)

```python
import psycopg2
import json
import pandas as pd

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="stroke_db",
    user="stroke_user",
    password="stroke_password"
)

# Query data
query = """
    SELECT id, label, status, coordinates, draw_time, stroke_count, created_at
    FROM stroke_data
    ORDER BY created_at DESC
    LIMIT 100
"""

df = pd.read_sql_query(query, conn)

# Parse JSONB coordinates
df['coordinates'] = df['coordinates'].apply(lambda x: json.loads(x) if x else [])

print(df.head())
conn.close()
```

---

## Data Analysis Examples

### Analyze Drawing Patterns

```python
import pandas as pd
import json
import numpy as np
import matplotlib.pyplot as plt

df = pd.read_csv('stroke_data.csv')

# Average drawn by digit
avg_by_digit = df.groupby('Label').agg({
    'Points_Count': 'mean',
    'Draw_Time_Sec': 'mean',
    'Stroke_Count': 'mean'
}).round(2)

print("Statistics by Digit:")
print(avg_by_digit)

# Condition comparison
condition_stats = df.groupby('Condition_Name').agg({
    'Points_Count': ['mean', 'std'],
    'Draw_Time_Sec': ['mean', 'std']
}).round(2)

print("\nCondition Comparison:")
print(condition_stats)

# Visualize
fig, axes = plt.subplots(1, 3, figsize=(15, 4))

df.boxplot(column='Points_Count', by='Condition_Name', ax=axes[0])
axes[0].set_title('Points by Condition')

df.boxplot(column='Draw_Time_Sec', by='Condition_Name', ax=axes[1])
axes[1].set_title('Draw Time by Condition')

df.boxplot(column='Stroke_Count', by='Condition_Name', ax=axes[2])
axes[2].set_title('Stroke Count by Condition')

plt.tight_layout()
plt.show()
```

---

## Next Steps

1. **Collect data** using your app
2. **Export CSV or JSON** from the Data Viewer
3. **Load with pandas/PyTorch/TensorFlow** using the examples above
4. **Extract features** based on your ML goals
5. **Train your model** on the handwriting patterns
6. **Evaluate** on different writing conditions (clean, overlap, etc.)

---

## Tips for Best Results

✅ **Collect diverse data** - Get samples from multiple people if possible
✅ **Balance conditions** - Ensure equal samples of clean/slight/strong overlap
✅ **Normalize coordinates** - Canvas is 400×400, so divide by 400
✅ **Handle variable length** - Use padding or interpolation for variable-length sequences
✅ **Use augmentation** - Rotate, scale, translate strokes for more training data
✅ **Consider temporal info** - RNNs/LSTMs can use stroke sequences directly
✅ **Check conditions matter** - Handwriting style significantly affects recognition

---

## Common Issues & Solutions

**Issue**: Coordinates are very long (1000+ points)  
**Solution**: Resample using interpolation or downsample: `coords[::2]`

**Issue**: Different digit ranges (10-1009 instead of 0-9)  
**Solution**: Extract last digit: `label % 10`

**Issue**: Memory error with full dataset  
**Solution**: Use batch processing or load in chunks: `pd.read_csv(file, chunksize=100)`

**Issue**: Imbalanced classes  
**Solution**: Use class weights in training or oversample minority classes
