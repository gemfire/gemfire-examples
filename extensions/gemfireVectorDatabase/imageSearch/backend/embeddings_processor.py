import os
import pickle
import random
import zipfile
from datetime import datetime
from functools import lru_cache

from PIL import Image
from sentence_transformers import SentenceTransformer, util
from tqdm.auto import tqdm

# Every external download location can be overridden with an environment variable,
# so the example works behind an artifact mirror without committing mirror details.
#
#   IMAGE_SEARCH_MODEL             Sentence Transformers model name or local model directory.
#                                  Must be a CLIP-style model that embeds text and images into the
#                                  same vector space. Hugging Face downloads also honor HF_ENDPOINT.
#   IMAGE_SEARCH_DATASET_BASE_URL  Base URL that hosts the image zip and precomputed embeddings.
#   IMAGE_SEARCH_USE_PRECOMPUTED   true/false. Defaults to true only for clip-ViT-B-32, because the
#                                  precomputed embeddings were produced with that model.
#   IMAGE_SEARCH_SAMPLE_SIZE       Number of images to encode when not using precomputed
#                                  embeddings. 0 encodes every image. Default 100.
#   IMAGE_SEARCH_DEVICE            Torch device for encoding, e.g. cpu, cuda, mps. Auto-detected if unset.
DEFAULT_MODEL = 'clip-ViT-B-32'
MODEL_NAME = os.getenv('IMAGE_SEARCH_MODEL', DEFAULT_MODEL)
DATASET_BASE_URL = os.getenv(
    'IMAGE_SEARCH_DATASET_BASE_URL',
    'https://public.ukp.informatik.tu-darmstadt.de/reimers/sentence-transformers/datasets/')
if not DATASET_BASE_URL.endswith('/'):
    DATASET_BASE_URL += '/'

PRE_COMPUTED_EMBEDDINGS_FOLDER = 'static/pre_computed_embeddings/'
PHOTO_FILENAME = 'unsplash-25k-photos.zip'
EMBEDDINGS_FILENAME = 'unsplash-25k-photos-embeddings.pkl'
PRE_COMPUTED_URL = DATASET_BASE_URL + EMBEDDINGS_FILENAME
PHOTO_URL = DATASET_BASE_URL + PHOTO_FILENAME

def _env_flag(name, default):
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in ('1', 'true', 'yes')


_IS_DEFAULT_MODEL = os.path.basename(MODEL_NAME.rstrip('/')) == DEFAULT_MODEL
USE_PRECOMPUTED_EMBEDDINGS = _env_flag('IMAGE_SEARCH_USE_PRECOMPUTED', _IS_DEFAULT_MODEL)
SAMPLE_SIZE = int(os.getenv('IMAGE_SEARCH_SAMPLE_SIZE', '100'))
DEVICE = os.getenv('IMAGE_SEARCH_DEVICE') or None
ENCODE_BATCH_SIZE = 32
TOP_K = 100

if USE_PRECOMPUTED_EMBEDDINGS and not _IS_DEFAULT_MODEL:
    print(f"WARNING: precomputed embeddings were made with {DEFAULT_MODEL}; "
          f"queries encoded with {MODEL_NAME} will not match them.")


@lru_cache(maxsize=1)
def get_model():
    """Load the model once and reuse it for every request."""
    return SentenceTransformer(MODEL_NAME, device=DEVICE)


def load_embeddings(images_folder):
    download_images_if_not_present(images_folder)

    if USE_PRECOMPUTED_EMBEDDINGS:
        return create_embeddings_precomputed()

    images = sorted(os.path.join(images_folder, image) for image in os.listdir(images_folder)
                    if image.lower().endswith('.jpg'))
    if 0 < SAMPLE_SIZE < len(images):
        images = random.sample(images, SAMPLE_SIZE)

    print(f"Encoding {len(images)} images with {MODEL_NAME}: "
          + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    model = get_model()
    embeddings_to_load = []
    for start in tqdm(range(0, len(images), ENCODE_BATCH_SIZE), desc='Encoding'):
        batch = images[start:start + ENCODE_BATCH_SIZE]
        pil_images = [Image.open(path).convert('RGB') for path in batch]
        vectors = model.encode(pil_images, batch_size=ENCODE_BATCH_SIZE)
        for path, vector in zip(batch, vectors):
            embeddings_to_load.append({"key": os.path.basename(path), "vector": vector.tolist()})
    print("Embeddings Created: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    return embeddings_to_load


def download_images_if_not_present(images_folder):
    if os.path.exists(images_folder) and any(f.lower().endswith('.jpg') for f in os.listdir(images_folder)):
        return

    os.makedirs(images_folder, exist_ok=True)
    photo_file_path = os.path.join(images_folder, PHOTO_FILENAME)

    if not os.path.exists(photo_file_path):
        util.http_get(PHOTO_URL, photo_file_path)

    with zipfile.ZipFile(photo_file_path, 'r') as zf:
        for image in tqdm(zf.infolist(), desc='Extracting'):
            zf.extract(image, images_folder)


def create_embeddings_precomputed():
    precomputed_embeddings_file = os.path.join(PRE_COMPUTED_EMBEDDINGS_FOLDER, EMBEDDINGS_FILENAME)

    if not os.path.exists(precomputed_embeddings_file):
        os.makedirs(PRE_COMPUTED_EMBEDDINGS_FOLDER, exist_ok=True)
        util.http_get(PRE_COMPUTED_URL, precomputed_embeddings_file)

    with open(precomputed_embeddings_file, 'rb') as f_in:
        img_names, img_emb = pickle.load(f_in)

    print("Images:", len(img_names))
    return [{"key": os.path.basename(name), "vector": vector.tolist()}
            for name, vector in zip(img_names, img_emb)]


def create_query_embedding(search_query):
    query_vector = get_model().encode(search_query)
    return {
        "vector": query_vector.tolist(),
        "top-k": TOP_K,
        "k-per-bucket": TOP_K,
        "include-metadata": False
    }
