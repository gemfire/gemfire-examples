# GemFire Image Search

An image search web app built on Tanzu GemFire and the Tanzu GemFire Vector Database extension.

A CLIP model (`clip-ViT-B-32`) maps text and images into the same vector space. About 25,000 image embeddings are stored in a GemFire vector index. A text query is encoded with the same model and GemFire returns the nearest images.

## Requirements

- [Tanzu GemFire 10.3+](https://support.broadcom.com/group/ecx/productfiles?subFamily=VMware%20Tanzu%20GemFire&displayGroup=VMware%20Tanzu%20GemFire&release=10.3.6&os=&servicePk=551199&language=EN). Tested with 10.3.6.
- [Tanzu GemFire Vector Database 2.0+](https://support.broadcom.com/group/ecx/productfiles?subFamily=VMware%20Tanzu%20GemFire%20Vector%20Database&displayGroup=VMware%20Tanzu%20GemFire%20Vector%20Database&release=2.0.2&os=&servicePk=547682&language=EN). Tested with 2.0.2. Vector Database 2.0 requires GemFire 10.3+. For GemFire 10.0 to 10.2, use Vector Database 1.2.x.
- JDK 17+
- Python 3.9+
- Node 20.19+ (or 22.12+) and npm

## Start GemFire

Put the Vector Database `.gfm` file in a directory, for example `./modules`.

### Option A: executable JAR

Run each member in its own terminal. JVM options such as `-Xmx` go before `-jar`.

```shell
java -jar vmware-gemfire-10.3.6.jar locator --name=locator1

java -Xmx4g -jar vmware-gemfire-10.3.6.jar server \
  --name=gemfire-image-search \
  --locators="localhost[10334]" \
  --modules=./modules \
  --start-rest-api \
  --http-service-port=8081
```

### Option B: gfsh (TAR-ball install)

```shell
export GEMFIRE_EXTENSIONS_REPOSITORY_PATH=$PWD/modules
gfsh
gfsh> start locator
gfsh> start server --name=gemfire-image-search --start-rest-api --http-service-port=8081
```

Check that the Vector Database REST API is up:

```shell
curl http://localhost:8081/gemfire-vectordb/v1/indexes
```

## Start the web app

```shell
cd frontend
npm install
npm run build

cd ../backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://localhost:5000.

The frontend is a small React app built with [Vite](https://vite.dev). Flask serves the production build from `frontend/build`. To work on the UI with hot reload, keep Flask running and run `npm run dev` in `frontend`. The Vite dev server proxies API and image requests to Flask; set `IMAGE_SEARCH_BACKEND_URL` if Flask isn't on `http://localhost:5000`.

## Use the app

1. Click **Create Index**.
2. Click **Load Embeddings**. On the first run this step:
   - downloads and extracts the image dataset (about 1.9 GB, 25,000 images) to `backend/static/images`, unless images are already there;
   - downloads the precomputed embeddings file;
   - bulk loads the embeddings into GemFire.
3. Type a description, for example "astronaut in the desert", and search. GemFire indexes the embeddings in the background, so wait a few seconds after loading before your first search.

Results with a score at or below 0.60 are filtered out. Each query asks for the top 100 matches.

## Configuration

Every external endpoint can be overridden with an environment variable. If your organization requires all artifacts to come from an internal mirror, point these at your mirror. You don't need to change any code.

| Variable | Default | Purpose |
|---|---|---|
| `GEMFIRE_VECTORDB_URL` | `http://localhost:8081/gemfire-vectordb/v1` | Vector Database REST API base URL |
| `IMAGE_SEARCH_PORT` | `5000` | Web app port. On macOS, AirPlay Receiver often holds 5000 |
| `IMAGE_SEARCH_MIN_SCORE` | `0.60` | Minimum similarity score to return |
| `IMAGE_SEARCH_MODEL` | `clip-ViT-B-32` | Sentence Transformers model name, or a path to a local model directory. See [Choosing a model](#choosing-a-model) |
| `HF_ENDPOINT` | Hugging Face | Hugging Face endpoint used to download the model (standard `huggingface_hub` variable) |
| `IMAGE_SEARCH_USE_PRECOMPUTED` | `true` for `clip-ViT-B-32`, otherwise `false` | Load the precomputed embeddings instead of encoding images |
| `IMAGE_SEARCH_SAMPLE_SIZE` | `100` | Images to encode when not using precomputed embeddings. `0` encodes all of them |
| `IMAGE_SEARCH_DEVICE` | auto | Torch device for encoding: `cpu`, `cuda` or `mps` |
| `IMAGE_SEARCH_DATASET_BASE_URL` | UKP / TU Darmstadt public dataset host | Base URL hosting `unsplash-25k-photos.zip` and `unsplash-25k-photos-embeddings.pkl` |

npm and pip read their registries from your own user-level configuration (`~/.npmrc`, `pip.conf` or `PIP_INDEX_URL`), so no registry is committed here.

If your npm mirror rebuilds packages, so their checksums differ from npmjs, installing from a lockfile generated against npmjs fails with `EINTEGRITY`. In that case, install with `npm install --no-package-lock`, and don't commit a lockfile generated against the mirror.

## Choosing a model

The model must be a CLIP-style model, one that embeds both text and images into the same vector space. Text-only embedding models and chat LLMs won't work.

- **`clip-ViT-B-32` (default).** The precomputed embeddings were made with this model, so loading is fast and no image encoding is needed. A local copy works too: set `IMAGE_SEARCH_MODEL=/path/to/clip-ViT-B-32`.
- **Any other CLIP-style Sentence Transformers model**, for example `clip-ViT-L-14`. The precomputed embeddings don't match other models, so the app encodes the images itself when you click **Load Embeddings**. Set `IMAGE_SEARCH_SAMPLE_SIZE=0` to encode all 25,000 images, which takes a long time on a CPU. Use a GPU (`cuda`) or Apple Silicon (`mps`) if you can.

Delete and recreate the index whenever you change models, because vector sizes and spaces differ between models.

## Using your own images

- Put `.jpg` files in `backend/static/images`.
- Set `IMAGE_SEARCH_USE_PRECOMPUTED=false`.
- The app encodes `IMAGE_SEARCH_SAMPLE_SIZE` images (default 100). On a laptop CPU, 1,500 images take about 20 minutes.
