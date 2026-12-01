# Manteis

Manteis is a domain-adaptation project for creating a Percy Jackson creative-writing and narrative-continuation bot based on `unsloth/Qwen2.5-7B`.

The project uses QLoRA continued pretraining (CPT) to adapt the base language model to Rick Riordan's Percy Jackson prose style, pacing, humor, dialogue, and mythological world-building. The end goal is a locally hosted assistant that can continue Percy Jackson-style stories from an introductory prompt or unfinished passage.

## Core Purpose

The central goal is to adapt a general-purpose base model into a domain-specific narrative-writing model. Training emphasizes:

- Fast, character-driven pacing
- First-person narration and conversational humor
- Percy Jackson-style dialogue and scene structure
- Modern demigod life intersecting with Greek mythology
- Consistent mythological lore, settings, and character dynamics
- Coherent story continuation from a supplied narrative prompt

This project is intended for creative writing and narrative experimentation, not as a general-purpose instruction-following assistant or as an official Percy Jackson publication.

## Training Pipeline

The complete workflow is implemented in `manteis.ipynb` at the repository root.

1. **PDF extraction**
   - Processes multiple source PDFs with PyMuPDF (`fitz`).
   - Uses embedded PDF tables of contents to identify the primary story range.
   - Falls back to heuristic page detection for PDFs without bookmarks or a usable ToC.
   - Removes header/footer margins, decorative chapter numerals, and front-matter or back-matter sections.
   - Normalizes text and joins hyphenated line breaks.

2. **Corpus assembly**
   - Cleans each extracted PDF into narrative paragraphs.
   - Separates books with `===BOOK_BOUNDARY===` markers.
   - The extraction implementation is available in `extractor.py`.

3. **CPT chunking**
   - Splits each book independently on paragraph boundaries.
   - Produces chunks of approximately 750 words.
   - Appends the tokenizer's `<|endoftext|>` EOS token to each chunk.
   - Creates an approximately 95/5 shuffled train-validation split.

4. **Packed sequence training**
   - Uses 2048-token sequences with dataset packing.
   - Trains a causal language model objective on the packaged narrative corpus.

## Training Setup

The base model is `unsloth/Qwen2.5-7B`.

- Precision: 4-bit NF4 loading
- Method: QLoRA continued pretraining
- LoRA rank: `r=32`
- LoRA alpha: `32`
- LoRA dropout: `0`
- Target projections: `q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, and `down_proj`
- Trainable parameters: approximately 80.7M (1.05% of the model)
- Sequence length: 2048 tokens
- Batch size: 1 with 8 gradient accumulation steps
- Optimizer: `adamw_8bit`
- Learning rate: `5e-5`
- Scheduler: cosine
- Warmup: 5%
- Training epochs: 1.5
- Hardware: 15GB T4 GPU
- Random seed: 42

Validation loss converged from 2.370 at step 25 to 2.303 at step 75, with continued improvement across later checkpoints.

## Local Deployment

The adapted model is exported as a Q3_K_M GGUF quantization, approximately 3.3 GB in size, for local inference.

The intended deployment is as a base-completion writing model in Ollama on a GPU with 4 GB of VRAM. The model is prompted with raw story context rather than a chat/instruction template.

Example prompt format:

```text
The bus lurched around another corner, and I knew the night was about to get worse.

```

## Repository Contents

- `manteis.ipynb` - corpus chunking, QLoRA CPT training, and base-versus-fine-tuned generation comparison
- `extractor.py` - multi-PDF extraction and narrative page isolation
- `cleaned_novel.txt` - generated local corpus, excluded from version control
- `trainer_state.json` - training and validation-loss history
- `books/` - local source PDFs, excluded from version control
- `.gitignore` - excludes source text, model artifacts, checkpoints, and quantized weights

## Reproducing the Pipeline

### 1. Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate
pip install pymupdf transformers datasets torch unsloth
```

Dependency versions may vary across platforms, particularly CUDA and Unsloth versions.

### 2. Prepare the source corpus

Place source PDFs in `books/`, then run:

```bash
python extractor.py
```

This generates `cleaned_novel.txt` locally.

### 3. Run continued pretraining

Open `manteis.ipynb` in Google Colab or an equivalent CUDA environment. The notebook loads `unsloth/Qwen2.5-7B`, builds the 750-word chunks, applies 4-bit NF4 QLoRA, and trains packed 2048-token sequences.

## Disclaimer

No copyrighted Percy Jackson text or model weights are stored in this repository. Source PDFs and generated corpus files are excluded from version control and must be supplied locally by the user. Any trained adapter or GGUF model may contain learned patterns from the training corpus and should not be redistributed as official or original Rick Riordan content.

## License

No license is currently specified. All rights in the Percy Jackson characters, settings, and source text remain with their respective copyright holders. The training code and repository tooling may be used and reviewed subject to this disclaimer; they do not grant rights to the source text or to official franchise content.
