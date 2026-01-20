import spacy

nlp = spacy.load("en_core_web_sm")

# -------------------------
# Linguistic signal sets
# -------------------------

MODAL_AUX = {"must", "shall", "should", "will"}
OBLIGATION_PREDICATES = {"require", "required", "mandatory", "obligated"}

VENDOR_TERMS = {
    "vendor", "supplier", "provider",
    "bidder", "contractor", "offeror", "respondent"
}

NON_OBLIGATION_BLOCKS = {"heading", "title"}

# -------------------------
# Linguistic helpers
# -------------------------

def is_imperative(doc):
    """
    Imperative = root verb, no explicit subject
    Example: 'Describe your security controls.'
    """
    if len(doc) == 0:
        return False

    # Find the root token (verb that is the head of the sentence)
    root = None
    for tok in doc:
        if tok.dep_ == "ROOT":
            root = tok
            break
    
    if not root:
        return False
    
    has_subject = any(tok.dep_ in ("nsubj", "nsubjpass") for tok in doc)

    return root.pos_ == "VERB" and not has_subject


def has_modal_aux(doc):
    """
    Modal auxiliary obligation:
    'The vendor shall provide logs.'
    """
    return any(
        tok.pos_ == "AUX" and tok.lemma_.lower() in MODAL_AUX
        for tok in doc
    )


def has_obligation_predicate(doc):
    """
    Predicate obligation:
    'Documentation is required.'
    """
    return any(
        tok.lemma_.lower() in OBLIGATION_PREDICATES
        and tok.pos_ in {"VERB", "ADJ"}
        for tok in doc
    )


def vendor_is_subject(doc):
    """
    Vendor is the grammatical subject
    """
    for tok in doc:
        if tok.dep_ in ("nsubj", "nsubjpass"):
            if tok.text.lower() in VENDOR_TERMS:
                return True
    return False

# -------------------------
# Core obligation detector
# -------------------------

def is_obligation_spacy(block):
    text = block.get("text", "").strip()
    block_type = block.get("block_type")


    if not text:
        return False

    if block_type in NON_OBLIGATION_BLOCKS:
        return False

    # Table / checklist override (but NOT headers)
    if block_type in {"table_row", "checklist"}:
        if block.get("is_header", False):
            return False
        return True

    # Linguistic analysis
    doc = nlp(text)

    # Imperative → obligation
    if is_imperative(doc):
        return True

    # Modal or predicate obligation + vendor agent
    if (has_modal_aux(doc) or has_obligation_predicate(doc)) and vendor_is_subject(doc):
        return True

    return False


# -------------------------
# Main processing function
# -------------------------

def detect_obligations_from_blocks(blocks_json_path, output_json_path):
    """
    Read blocks from JSON file, detect obligations, and save to output file
    
    Args:
        blocks_json_path: Path to the input blocks JSON file
        output_json_path: Path to save the detected obligations
    """
    import json
    
    # Load blocks from JSON file
    print(f"Loading blocks from {blocks_json_path}...")
    with open(blocks_json_path, "r", encoding="utf-8") as f:
        blocks = json.load(f)
    
    print(f"Total blocks loaded: {len(blocks)}")
    
    # Detect obligations
    obligations = []
    for block in blocks:
        if is_obligation_spacy(block):
            obligations.append(block)
    
    print(f"Obligations detected: {len(obligations)}")
    
    # Save obligations to output file
    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(obligations, f, indent=4, default=str)
    
    print(f"Obligations saved to {output_json_path}")
    
    return obligations


# -------------------------
# Main execution
# -------------------------

if __name__ == "__main__":
    # Configure file paths
    input_file = input("Enter the file path of the input file : ")
    output_file = input("Enter the file path of the output file : ")
    
    # Process blocks and detect obligations
    obligations = detect_obligations_from_blocks(input_file, output_file)
    
    # Display sample results
    print("\n" + "="*50)
    print("Sample Obligations (first 3):")
    print("="*50)
    for i, oblig in enumerate(obligations[:3], 1):
        print(f"\n--- Obligation {i} ---")
        print(f"Type: {oblig.get('block_type', 'N/A')}")
        print(f"Page: {oblig.get('page', 'N/A')}")
        print(f"Text: {oblig.get('text', '')[:150]}...")
        if oblig.get('block_type') == 'table_row':
            print(f"Table Type: {oblig.get('table_type', 'N/A')}")
            print(f"Cells: {oblig.get('cells_normalized', oblig.get('cells', []))}")
