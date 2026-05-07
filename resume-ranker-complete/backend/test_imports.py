print("Importing spacy...", flush=True)
import spacy
print("spacy imported.", flush=True)

print("Importing sklearn...", flush=True)
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
print("sklearn imported.", flush=True)

print("Importing sentence_transformers...", flush=True)
from sentence_transformers import SentenceTransformer
print("sentence_transformers imported.", flush=True)
