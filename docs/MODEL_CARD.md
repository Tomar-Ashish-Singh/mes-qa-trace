# Model Card — ML assist
- Document classifier (6 classes), field extraction (cert_id/date/material),
  exception-ranking model. Rules decide, ML ranks, engineers dispose.
- Trained/evaluated on synthetic data only (6,000 docs, Colab Tesla T4,
  CUDA 13.0, PyTorch 2.14.1): classifier 1.0, extraction 1.0, ranking 0.8167.
- Limitations: synthetic templates are easy; no real MES documents, no OCR
  on real scans yet, no defence-user validation. Never use ML output to
  certify quality or approve payment.
