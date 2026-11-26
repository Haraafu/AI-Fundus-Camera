# Retiscope

Retiscope is a research prototype for fundus-image processing and AI-assisted diabetic-retinopathy screening. It combines an image preprocessing and EfficientNetB3 training pipeline with a Node.js backend, MongoDB account-scoped persistence, and a separate Python AI service.

The project is intended for academic and research use. It is not a certified medical device, does not replace clinical examination, and must not be used as the sole basis for a medical decision.

## Accounts

Image uploads first pass a local semantic fundus-image validator. Non-fundus
and uncertain images are rejected before storage and DR inference, including
direct camera uploads. See [input validation](docs/image-input-validation.md).

The English Retiscope interface supports registration, sign-in, sign-out, and a private patient workspace for each user. Accounts and sessions are stored in MongoDB. Read [authentication](docs/authentication.md) for camera tokens, API access, and treatment of legacy records.

## Capabilities

The repository provides the following working components:

- A local Express backend for creating examinations, receiving fundus images, validating uploads, coordinating inference, and returning stored results.
- A FastAPI AI service with health/readiness endpoints, explicit mock/model mode, and a structured image-prediction contract.
- MongoDB stores for accounts, sessions, patients, examinations, uploaded-image metadata, and AI results.
- Image upload validation for supported formats, decompression-bomb protection, maximum file size, maximum pixel count, and image-content verification.
- Examination status tracking from creation through image receipt, processing, completion, or failure.
- A deterministic mock adapter for integration tests and a TensorFlow adapter that loads a configured `.keras` model.
- Shared preprocessing for one image, the batch script, and the AI service; original and processed images are stored separately with preprocessing parameters and version.
- An audited binary EfficientNetB3 training workflow with mixed balanced sampling, augmentation, validation macro-F1 checkpoint selection, early stopping, and fine-tuning; historical five-class experiments remain available.
- Integration tests covering successful requests, validation failures, AI failures, timeouts, concurrent uploads, persistence, and corrupted images.
- A smoke-test script for exercising the local backend with a dataset image.
- A frontend MVP with dashboard, patient history, examination upload, original/processed images, and model results.
- Class-specific Grad-CAM overlays and activation maps from the actual integrated checkpoint, with explicit unavailable status when an explanation cannot be generated.
- An HTTP camera contract, status telemetry, and a simulated camera client. See [device interface](docs/devices.md) and [demo guide](docs/demo.md).

## Frontend and Branding

The frontend uses plain JavaScript and CSS. Express serves the full application directly, with no frontend build step required for local backend use. The shared [Retiscope logo](apps/frontend/retiscope-logo.svg) appears in the sidebar, login/registration pages, and favicon. Theme preferences are saved under `retiscope-theme`, with a fallback to the previous preference key.

For a frontend-only preview, run:

```powershell
node apps/frontend/build.mjs
```

This produces `apps/frontend/dist/` with the JavaScript, stylesheet, theme script, and SVG logo. The preview makes no backend requests, displays unavailable data as dashes, and disables account/patient/examination actions that require the backend. It does not deploy or connect the full application. See the [frontend README](apps/frontend/README.md) for the existing Vercel configuration.

## System Flow

```text
Client
  -> Express backend
  -> File checks + local semantic fundus-image validation
  -> Original image storage
  -> Python AI service
  -> Shared preprocessing + mock or TensorFlow model prediction
  -> MongoDB account-scoped persistence
  -> Examination result
```

Uploaded originals are preserved in `data/uploads/`. The backend forwards the image to the AI service, stores the returned 300 x 300 processed PNG under a different filename, persists the result and preprocessing metadata, and exposes the completed examination through its API.

## Services and API

### Node.js backend

The backend listens on `http://127.0.0.1:3001` by default.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Check backend availability |
| `GET` | `/api/device-contract` | Read camera upload fields, limits, and retry policy |
| `POST` | `/api/examinations` | Create an examination |
| `POST` | `/api/examinations/:id/images` | Upload and analyse one fundus image |
| `GET` | `/api/examinations/:id` | Retrieve examination, image, and result data |

Creating an examination requires a patient identifier, eye selection (`LEFT` or `RIGHT`), and capture type (`MACULA_CENTERED` or `OPTIC_DISC_CENTERED`). Uploaded files must be PNG or JPEG images. The default maximum upload size is 10 MiB and the default maximum image size is 40 megapixels.

### Receiving camera images over local Wi-Fi

Start the AI service first, then run `npm run backend:lan` instead of the normal backend command. This binds the backend to local network interfaces and prints candidate IPv4 URLs without editing `.env` or switching database mode. The camera sends HTTP multipart requests to the laptop's Wi-Fi IPv4 address on port 3001, not to localhost. Only the backend needs to be reachable from the device.

Use `/health`, `/api/system`, and `/api/device-contract` to check connectivity, AI readiness, and upload requirements. The [hardware integration guide](docs/devices.md) contains PowerShell/curl examples, error responses, timeout handling, and the shared acceptance checklist. MQTT is not required by this HTTP receiver and has not been implemented. Cross-device Wi-Fi and physical-camera tests remain a joint hardware/software step.

### Python AI service

The FastAPI service listens on `http://127.0.0.1:8000` by default. Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Report service and model status |
| `GET` | `/ready` | Return 200 for a ready adapter, 503 when the selected model adapter is unavailable |
| `POST` | `/predict` | Validate an image and return a prediction contract |

The default service uses `AI_MODE=mock`: preprocessing is real and predictions are dummy. The following example is the deterministic five-class mock response; the active real model instead returns binary `No_DR`/`DR` probabilities and `riskLevel=NOT_ASSESSED`:

```json
{
  "success": true,
  "prediction": {
    "class": "Moderate",
    "confidence": 0.81
  },
  "probabilities": {
    "No_DR": 0.02,
    "Mild": 0.07,
    "Moderate": 0.81,
    "Severe": 0.08,
    "Proliferative_DR": 0.02
  },
  "riskLevel": "MEDIUM",
  "modelVersion": "mock-v0",
  "isMock": true,
  "preprocessingVersion": "fundus-prep-v1"
}
```

The full response additionally carries `preprocessing` with a processed PNG encoded as base64 and its parameters; see [API contract](docs/api.md). The backend validates and stores that PNG without retaining base64 in the database.

`AI_MODE=model` loads the Keras checkpoint configured by `MODEL_PATH`. `MODEL_CLASS_NAMES` must list the two binary or five severity outputs in their training order; the adapter maps them to the canonical API labels. A missing checkpoint returns `MODEL_NOT_READY`, and a load failure returns `MODEL_LOAD_FAILED`; model mode never falls back to mock. Configure the same mode on both services. See [model contract](docs/model-contract.md).

## Examination Lifecycle

An examination follows this state model:

```text
CREATED -> IMAGE_RECEIVED -> PROCESSING -> COMPLETED
                                      \\-> FAILED
```

The backend preserves the original upload when processing fails and records an error code and message. A second upload for the same examination is rejected after the first upload has started; a new examination should be created for a retake. If the backend restarts during processing, the interrupted examination is marked as failed.

Semantic input rejection occurs before storage and processing, leaving an existing examination `CREATED` so the client can retry with a valid image. A separate audit can mark older invalid-image records `REJECTED`, removing their active screening result and report/Grad-CAM availability while preserving audit history. See [input validation](docs/image-input-validation.md).

## Data Storage

Normal backend startup requires MongoDB. SQLite remains available only in isolated regression tests. MongoDB stores:

- `patients`: patient identifiers and creation timestamps.
- `examinations`: examination metadata and lifecycle status.
- `fundus_images`: uploaded-image metadata and file references.
- `ai_results`: prediction, confidence, probabilities, risk level, model version, and mock flag.

The service stores extensible JSON documents for examination, image, and AI-result records. Uploaded files are stored under `data/uploads/` while the database keeps their metadata and references.

Configure `DATABASE_URL` and optionally `DATABASE_NAME` in the ignored local `.env`. MongoDB stores accounts, hashed passwords, sessions, and owner-scoped patient/examination data. Transactions keep examination updates consistent. Image files remain in `UPLOAD_DIR`, with metadata in MongoDB. See [authentication and account isolation](docs/authentication.md).

### MongoDB Atlas Startup Failures

If MongoDB cannot connect, the backend exits without switching to SQLite. The Node SQLite experimental warning is unrelated to MongoDB connectivity.

- `queryTxt ETIMEOUT` or `querySrv ETIMEOUT`: your DNS resolver could not resolve the Atlas connection records. Check TXT records for your cluster hostname and SRV records for `_mongodb._tcp.<cluster-hostname>`. Try an approved alternative DNS resolver or network if these lookups time out.
- TLS alerts or server-selection timeouts: in Atlas **Network Access**, allow your current public IP (VPN or network changes can change it). Confirm the cluster is running and your firewall/VPN permits outbound TCP 27017 to its nodes. These errors occur before authentication and do not by themselves prove the password is wrong.
- Check the connection string and database user credentials after connectivity is working. URL-encode special characters in credentials. Never disable TLS certificate validation to work around this failure.

A valid MongoDB connection is required even for local account testing. Empty `DATABASE_URL` stops normal backend startup. Legacy records without an owner remain preserved but invisible to all new accounts.

## Machine-Learning Pipeline

### Active model and dataset labels

The active model has two outputs, ordered `No DR`, `DR`. The API maps these to `No_DR` and `DR`. Dataset grade 0 maps to No DR; grades 1-4 map to DR. The binary model does not grade disease severity or assign a clinical risk category; its stored risk level is `NOT_ASSESSED`.

The original dataset grades are retained for provenance and historical five-class experiments:

| Label | Class |
| --- | --- |
| `0` | `No_DR` |
| `1` | `Mild` |
| `2` | `Moderate` |
| `3` | `Severe` |
| `4` | `Proliferate_DR` |

These dataset codes do not establish the trained model's neuron order. Model integration requires the checkpoint's actual output order, configured with `MODEL_CLASS_NAMES`. Historical five-class results remain readable, including the explicit alias from `Proliferate_DR` to `Proliferative_DR`. No DR means no diabetic retinopathy according to the dataset label, not absence of all eye diseases.

### Preprocessing

Run `preprocess.py` to transform the source dataset from `colored_images/` into `preprocessed_images/`. For each image, the pipeline:

1. Finds the source file using its `id_code` from `train.csv`.
2. Converts OpenCV BGR data to RGB.
3. Crops black borders around the fundus image.
4. Resizes the image to 300 x 300 pixels.
5. Applies CLAHE contrast enhancement in LAB colour space.
6. Applies light Gaussian denoising.
7. Saves a PNG in the corresponding class directory.

Both batch and service code use `fundus/preprocessing.py`. To process one image and compare against an existing training PNG:

```powershell
.\.venv\Scripts\python.exe -m fundus.preprocessing colored_images/Moderate/000c1434d8d7.png --output data/preprocessing/processed.png --reference preprocessed_images/Moderate/000c1434d8d7.png
```

The output PNG has a JSON sidecar with parameters, hashes, and pixel comparison. Model input preparation keeps RGB values in 0–255 as float32, matching the integrated EfficientNetB3 checkpoint's internal rescaling.

### Training

Training and evaluation utilities live under `scripts/ml/`. The current binary workflow combines EyePACS, APTOS, and selected Mendeley DR data, audits duplicates and label conflicts, preserves train/validation/test boundaries, and selects the checkpoint using validation macro F1. After obtaining the source datasets, the preparation and training entry points are:

```powershell
python scripts/ml/prepare_combined_dr.py
python scripts/ml/prepare_binary_dr.py
python scripts/ml/train_combined_binary.py
```

Full training is intended for a GPU. See [combined binary training](docs/combined-training.md) for data acquisition, auditing, private Kaggle packaging, and evaluation policy. Baseline, regularized, ordinal, and legacy fine-tuning scripts remain historical experiments; they do not describe the active checkpoint.

The active checkpoint is the binary EfficientNetB3 at `models/kaggle-binary/combined_dr_binary_b3_v1/best.keras`. Its inference export is included in Git (44.5 MB), so cloning or pulling this repository also downloads the model; Git LFS and access to the private Kaggle job are not required. Optimizer state was removed, with all 499 weights and predictions on three local images verified identical to the original training checkpoint. Older checkpoints have been removed locally; their training scripts remain available as historical experiments. See [binary evaluation](docs/combined-training.md#hasil-evaluasi-model-biner) and [integration validation](docs/integration.md).

### Current Test Metrics

Model version: `combined-dr-binary-b3-v1-kaggle-v3`. The saved evaluation uses **5,553 test images**, DR as the positive class, and a decision threshold of **0.5**.

| Metric | Test result |
| --- | ---: |
| Accuracy | 83.94% |
| Sensitivity / recall / true positive rate (DR) | 60.54% |
| Specificity / true negative rate | 92.26% |
| Precision (DR) | 73.56% |
| F1-score (DR) | 66.42% |
| Macro F1 | 77.93% |
| ROC-AUC | 0.853 |

| Reference label | Predicted No DR | Predicted DR |
| --- | ---: | ---: |
| No DR | 3,779 (TN) | 317 (FP) |
| DR | 575 (FN) | 882 (TP) |

The model correctly detected 882 of 1,457 DR images and missed 575 at the current threshold. The predicted-positive fraction is 21.59% (1,199/5,553), which is distinct from sensitivity and does not measure population prevalence.

Counts and the five threshold-based metrics above were independently recomputed from the confusion matrix and matched the saved report. ROC-AUC and macro F1 are quoted from that report. The source is the local, Git-ignored `data/kaggle-results/combined-binary-v1/completed/combined_dr_binary_b3_v1/report.json`; the checked-in evaluation summary is in [combined-training.md](docs/combined-training.md#hasil-evaluasi-model-biner).

This historical test has already been inspected and is not a fresh external validation set. Results are per image, not per patient, and do not establish clinical performance or performance on the physical camera. Source-specific sensitivity varies; source groups can overlap. The research target above 90% has not been achieved.

### Exhibition Charts

The latest banner assets contain only the charts and their labels, with transparent backgrounds and no logo, large heading, or metric cards:

| Chart | PNG | Vector SVG |
| --- | --- | --- |
| Accuracy, sensitivity, specificity, precision, and F1 | [2,400 x 1,350](output/banner-retiscope/grafik-metrik-saja.png) | [SVG](output/banner-retiscope/grafik-metrik-saja.svg) |
| Binary confusion matrix with TP/TN/FP/FN | [1,800 x 1,600](output/banner-retiscope/grafik-confusion-matrix-saja.png) | [SVG](output/banner-retiscope/grafik-confusion-matrix-saja.svg) |

Download both charts in [the chart-only ZIP](output/banner-retiscope/retiscope-grafik-saja.zip). Earlier full-layout PNG/SVG/PDF versions, verified metrics in JSON/CSV, and interpretation notes are also available locally under `output/banner-retiscope/`.

To regenerate the chart-only files, install NumPy and Matplotlib in the Python environment and run:

```powershell
python output/banner-retiscope/create_chart_only.py
```

Regeneration also requires `create_charts.py` in that directory and the original local evaluation report. The script rechecks the report's class order, threshold, counts, and derived metrics. A ROC curve is not plotted because per-image prediction probabilities are absent from the local evaluation artifacts; the reported AUC alone cannot reconstruct the curve.

## Project Structure

```text
.
|-- apps/
|   |-- backend/
|   |   |-- src/
|   |   `-- test/
|   `-- frontend/              # Frontend application directory
|-- services/
|   |-- ai-service/             # FastAPI AI service
|   `-- pdf_generator/          # Examination PDF reports
|-- fundus/                     # Shared preprocessing, class mapping and adapters
|-- scripts/
|   |-- ml/                     # Training and model-evaluation utilities
|   `-- smoke.mjs               # Local API smoke test
|-- docs/
|   |-- project/                # Proposal, planner, PRD, and project assets
|   |-- api.md
|   |-- integration.md
|   |-- model-contract.md
|   `-- training.md
|-- data/
|   `-- uploads/                # Uploaded originals
|-- colored_images/             # Source dataset, ignored by Git
|-- preprocessed_images/        # Generated dataset, ignored by Git
|-- models/                     # Active binary inference model tracked; other outputs ignored
|-- output/
|   `-- banner-retiscope/        # Exhibition charts, metrics, and generation scripts
|-- preprocess.py
|-- train.csv
|-- package.json
`-- README.md
```

## Requirements

- Node.js 22.13 or later. SQLite is used only by the isolated regression suite.
- MongoDB with transaction support (for example, an authorized Atlas cluster).
- Python 3.11 or later (required by the pinned NumPy version).
- Python packages listed in `services/ai-service/requirements.txt`.
- TensorFlow and training dependencies when running training; pandas and tqdm when running the batch preprocessing script.
- A local copy of the dataset when running preprocessing, training, or the smoke test with a dataset image.

## Setup

Run these commands from the repository root.

```powershell
npm ci
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r services/ai-service/requirements.txt
Copy-Item .env.example .env
```

For real inference, set these values in `.env`:

```dotenv
AI_MODE=model
MODEL_PATH=./models/kaggle-binary/combined_dr_binary_b3_v1/best.keras
MODEL_VERSION=combined-dr-binary-b3-v1-kaggle-v3
MODEL_CLASS_NAMES=No DR,DR
```

Keep `AI_MODE=mock` for deterministic integration tests. The checked-in `.env.example` defaults to mock mode, while this workspace's local `.env` is configured for the integrated model.

Each teammate uses their own `.env` with an authorized MongoDB `DATABASE_URL`. Create your own account at `/register`; no default credentials are provided. Reports, uploaded images, datasets, and local credentials are excluded from Git. After pulling an existing checkout, update the model settings above and restart both services.

Start the AI service in one terminal:

```powershell
.\.venv\Scripts\python.exe services/ai-service/app.py
```

Start the backend in a second terminal:

```powershell
npm run backend
```

Open `http://127.0.0.1:3001/register` to create an account, then sign in to your private dashboard. It is served by the backend and requires no separate build step. The active binary model stores `riskLevel=NOT_ASSESSED`; rule-based severity/risk handling remains for historical five-class results. See [API contract](docs/api.md).

Run a local smoke test in a third terminal:

```powershell
npm run smoke -- "colored_images/Moderate/000c1434d8d7.png"
```

Replace the image path with a file that exists locally. Use anonymous patient identifiers for test data.

On Linux or macOS, use `.venv/bin/python` and run:

```bash
PYTHON=.venv/bin/python npm test
```

## Testing

Run backend and Python tests with:

```powershell
npm test
.\.venv\Scripts\python.exe -m pip install -r services/ai-service/requirements-dev.txt
.\.venv\Scripts\python.exe services/ai-service/test_ai_service.py
```

The backend suite starts the Python service in mock mode, uses temporary ports and SQLite, and cleans up after the run. It exercises successful mock inference with real preprocessing, byte preservation, persistence, upload validation, unavailable AI, timeouts, invalid responses, concurrency, model readiness errors, and mock/model mode mismatch. Python tests cover preprocessing, pixel scaling, class mapping, readiness, and missing-model handling. Use the smoke command with `AI_MODE=model` for a real end-to-end inference check.

## Configuration and Generated Files

The local environment can be configured through `.env` and `.env.example`. Common settings include the backend port, AI service URL, database location, and upload directory.

Generated datasets, training outputs, SQLite databases, uploads, virtual environments, logs, local environment files, and internal handover metadata are excluded through `.gitignore`. The active binary inference checkpoint and semantic input-validator runtime assets are explicitly included in Git. PDF files are ignored; exhibition PNG/SVG/ZIP files and generation scripts exist in this workspace but must be included separately when sharing them. User-facing API, model, training, and integration documentation remains under `docs/`.

## Limitations

- The checked-in environment template defaults to deterministic mock data; real inference requires `AI_MODE=model` and an available checkpoint.
- The integrated checkpoint is a binary research model trained on combined EyePACS, APTOS, and selected Mendeley data. Its current evaluation and source-specific limitations are documented in [combined-training.md](docs/combined-training.md#hasil-evaluasi-model-biner); older results in [training.md](docs/training.md) describe historical experiments.
- The repository does not provide a clinical image-quality gate, MQTT transport, or verified physical-camera integration.
- Grad-CAM describes model sensitivity on the processed image; it is not a validated lesion segmentation or clinical explanation.
- The backend provides account login and per-account data isolation. HTTPS is supplied by a reverse proxy such as Cloudflare Tunnel. Email verification and password recovery are not implemented.
- Image files remain on the backend disk; back up `UPLOAD_DIR` as well as MongoDB.
- Results are preliminary research output and require review by qualified healthcare professionals.

## License and Use

This project is an educational and research prototype. Review the repository's project materials and dataset terms before redistributing code, images, or trained models.

### PDF reports

The reporting CLI from branch `Report` is integrated with completed examinations. Install `python -m pip install -r services/pdf_generator/requirement.txt` and click **Download report** on the result page. The report includes the stored prediction, probabilities, processed image, available Grad-CAM overlay, and model provenance. Set `REPORT_PYTHON` if the generator requires a different Python interpreter. See [demo guide](docs/demo.md).
