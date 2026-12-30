# API Contract

Base URL: http://localhost:8000

## 1. Upload dataset
POST /api/dataset/upload

Input: CSV file

Expected response:
{
  "success": true,
  "message": "Dataset uploaded",
  "data": {
    "dataset_id": "sample-id",
    "columns": [],
    "row_count": 0
  },
  "error": null
}

## 2. Preview dataset
GET /api/dataset/{dataset_id}/preview

## 3. Clean dataset
POST /api/dataset/{dataset_id}/clean

## 4. Compare algorithms
POST /api/models/compare

## 5. Generate prediction
POST /api/predict