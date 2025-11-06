import os
import json
import re
from flask import Flask, render_template, request, jsonify, url_for, abort, redirect, session
from werkzeug.middleware.proxy_fix import ProxyFix
from pathlib import Path
import logging
import requests
import time
import math
import datetime
from collections import defaultdict
from logging.handlers import RotatingFileHandler
from functools import lru_cache
from flask_socketio import SocketIO, emit, join_room, leave_room
import uuid # For generating simple user IDs

# --- Enhanced Logging Setup ---
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

try:
    log_dir = Path(__file__).parent / 'logs'
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / 'kb_app.log'
    file_handler = RotatingFileHandler(log_file, maxBytes=1024*1024, backupCount=5, encoding='utf-8')
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    file_handler.setLevel(logging.INFO)
    logging.getLogger('').addHandler(file_handler)
    logger.info("File logging configured successfully.")
except Exception as e:
    logger.error(f"Failed to configure file logging: {e}")

# --- Flask App Setup ---
app = Flask(__name__, static_folder='../static', template_folder='../templates')
app.config['SECRET_KEY'] = os.environ.get('FLASK_SECRET_KEY', 'a_default_secret_key_change_me') # Needed for SocketIO
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# --- SocketIO Setup ---
socketio = SocketIO(app, async_mode='eventlet')
connected_users = {} # Simple in-memory store: {sid: user_info}

# --- Environment Configuration ---
OLLAMA_ENDPOINT = os.environ.get('OLLAMA_ENDPOINT', 'http://localhost:11434/api/generate')
OLLAMA_MODEL = os.environ.get('OLLAMA_MODEL', 'llama3:latest')
MCP_API_KEY = os.environ.get('MCP_API_KEY')

# --- Environment Variable Checks ---
if not OLLAMA_ENDPOINT:
    logger.warning("OLLAMA_ENDPOINT environment variable not set. Using default: http://localhost:11434/api/generate")
if not OLLAMA_MODEL:
    logger.warning("OLLAMA_MODEL environment variable not set. Using default: llama3:latest")
if not MCP_API_KEY:
    logger.warning("MCP_API_KEY environment variable not set. MCP API endpoint will likely fail authentication.")
    MCP_API_KEY = "dev-api-key"
    logger.info("Using default MCP_API_KEY='dev-api-key' for development.")
else:
    logger.info(f"MCP_API_KEY found (length: {len(MCP_API_KEY)})")
# --- End Environment Checks ---

# --- Data Directories and Video Metadata ---
#DATA_DIR = Path(__file__).parent.parent / 'data' # Old path
DATA_DIR = Path(__file__).parent / 'data' # New path pointing inside the app dir
VIDEO_METADATA_PATH = os.path.join(os.path.dirname(__file__), 'data', 'media', 'videos', 'videos.json') # Adjusted relative path

# Check if the primary path exists, if not, try the alternative (less ideal) structure
if not os.path.exists(VIDEO_METADATA_PATH):
    logger.warning(f"Primary video metadata path not found: {VIDEO_METADATA_PATH}. Trying alternative structure.")
    # Adjusting the alternative path logic slightly to reflect the data dir change
    alt_video_path_base = Path(__file__).parent.parent / 'data' # Path relative to workspace root if needed
    VIDEO_METADATA_PATH = alt_video_path_base / 'media' / 'videos' / 'videos.json'
    if not os.path.exists(VIDEO_METADATA_PATH):
         logger.error(f"Alternative video metadata path also not found: {VIDEO_METADATA_PATH}. Video features might be affected.")
         VIDEO_METADATA_PATH = None # Set to None if neither path works
    else:
         logger.info(f"Using alternative video metadata path: {VIDEO_METADATA_PATH}")
else:
    logger.info(f"Using primary video metadata path: {VIDEO_METADATA_PATH}")

# Load video metadata if path is valid
video_metadata = []
videos_by_id = {}
if VIDEO_METADATA_PATH and os.path.exists(VIDEO_METADATA_PATH):
    try:
        with open(VIDEO_METADATA_PATH, encoding='utf-8') as f:
            video_metadata = json.load(f)
        videos_by_id = {v['id']: v for v in video_metadata}
        logger.info(f"Successfully loaded video metadata from: {VIDEO_METADATA_PATH}")
    except FileNotFoundError: # Should be caught by os.path.exists, but kept for robustness
        logger.error(f"Video metadata file not found at {VIDEO_METADATA_PATH}. Video previews will be unavailable.")
    except Exception as e:
        logger.error(f"Error loading video metadata from {VIDEO_METADATA_PATH}: {e}")
else:
    logger.warning("Video metadata path is invalid or file doesn't exist. Video previews will be unavailable.")

# --- Content Loading and Caching ---
@lru_cache(maxsize=1)
def _cached_content_files():
    return _load_content_files_uncached()

def load_content_files(force_reload=False):
    """Load all content files recursively from the data directory, with optional cache."""
    if force_reload:
        _cached_content_files.cache_clear()
        return _load_content_files_uncached()
    return _cached_content_files()

def _load_content_files_uncached():
    """Load all content files recursively from the data directory."""
    content_files = {}
    if DATA_DIR.exists() and DATA_DIR.is_dir(): # Ensure DATA_DIR is a directory
        for file_path in DATA_DIR.rglob('*.json'):
            if not file_path.is_file(): # Skip directories that might end in .json
                continue
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    file_content = f.read()
                    # Basic check for empty files
                    if not file_content.strip():
                        logger.warning(f"Skipping empty JSON file: {file_path}")
                        continue
                    content = json.loads(file_content) # Parse content after reading
                relative_path = file_path.relative_to(DATA_DIR)
                # Ensure content is a dictionary
                if not isinstance(content, dict):
                    logger.warning(f"Skipping non-dictionary JSON content in: {file_path}")
                    continue
                content_id = str(relative_path.with_suffix('')).replace('\\', '/')
                content_files[content_id] = content
            except json.JSONDecodeError as e:
                logger.error(f"JSON Decode Error loading {file_path}: {e}. Skipping file.")
            except UnicodeDecodeError as e:
                logger.error(f"Unicode Decode Error loading {file_path} (ensure it is UTF-8 encoded): {e}. Skipping file.")
            except IOError as e:
                logger.error(f"I/O Error reading {file_path}: {e}. Skipping file.")
            except Exception as e:
                logger.error(f"Unexpected error loading {file_path}: {e}. Skipping file.")
    else:
        logger.error(f"Data directory not found or is not a directory: {DATA_DIR}")
    logger.info(f"Loaded {len(content_files)} content files successfully.")
    return content_files

def get_content_by_id(content_id):
    """Get specific content by ID (which includes the path)."""
    file_path = DATA_DIR / f"{content_id}.json"
    if file_path.exists() and file_path.is_file():
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            logger.error(f"JSON Decode Error loading {file_path}: {e}")
            return None
        except Exception as e:
            logger.error(f"Error loading {file_path}: {e}")
            return None
    else:
        logger.warning(f"Content file not found for ID: {content_id} at path: {file_path}")
        return None

def get_all_content_metadata():
    """Get metadata for all content files, including those in subdirs."""
    metadata = []
    content_files = load_content_files()
    for content_id, content in content_files.items():
        metadata.append({
            'id': content_id,
            'title': content.get('title', 'Untitled'),
            'description': content.get('description', '')
        })
    return metadata

def create_search_index():
    """Create a simple search index from content files."""
    search_index = []
    content_files = load_content_files()
    for content_id, content in content_files.items():
        title = content.get('title', '')
        description = content.get('description', '')
        search_index.append({
            'id': content_id,
            'title': title,
            'description': description,
            'content': f"{title} {description}",
            'type': 'metadata'
        })
        for i, section in enumerate(content.get('sections', [])):
            heading = section.get('heading', '')
            content_text = re.sub(r'<[^>]+>', '', section.get('content', ''))
            search_index.append({
                'id': content_id,
                'section_id': i,
                'title': heading,
                'content': f"{heading} {content_text}",
                'type': 'section'
            })
    return search_index

def search_content(query):
    """Enhanced search implementation with fuzzy matching and stopword filtering."""
    if not query or len(query) < 3:
        return []
    search_index = create_search_index()
    query = query.lower()
    results = []
    stopwords = set(['the', 'and', 'of', 'to', 'in', 'a', 'is', 'for', 'on', 'with', 'as', 'by', 'an', 'at', 'be', 'or', 'from'])
    query_terms = [term for term in re.findall(r'\w+', query) if term not in stopwords]
    for entry in search_index:
        content = entry.get('content', '').lower()
        title = entry.get('title', '').lower()
        relevance = 0
        if query in title:
            relevance += 5
        if query in content:
            relevance += 2
        # Fuzzy: count matching query terms
        term_matches = sum(1 for term in query_terms if term in content or term in title)
        relevance += term_matches
        # Count occurrences
        title_count = title.count(query)
        content_count = content.count(query)
        relevance += title_count * 2 + content_count
        if relevance > 0:
            result = {
                'id': entry['id'],
                'title': entry.get('title', ''),
                'relevance': relevance,
                'type': entry.get('type')
            }
            if entry.get('type') == 'section':
                result['section_id'] = entry.get('section_id')
            results.append(result)
    results.sort(key=lambda x: x['relevance'], reverse=True)
    return results[:10]

# --- NEW: Suggestion Endpoint ---
@app.route('/api/ai-suggestions')
def api_suggestions():
    query = request.args.get('query', '').lower()
    if not query or len(query) < 2: # Require at least 2 characters
        return jsonify([])

    suggestions = []
    content_files = load_content_files() # Use cached content ideally
    suggestion_limit = 10

    # Check titles first
    for content_id, content in content_files.items():
        title = content.get('title', '')
        if query in title.lower():
            suggestions.append({
                'id': content_id,
                'type': 'page',
                'text': title,
                'url': url_for('detail_page', content_id=content_id)
            })
            if len(suggestions) >= suggestion_limit:
                break # Stop if limit reached

    # If not enough suggestions, check section headings
    if len(suggestions) < suggestion_limit:
        for content_id, content in content_files.items():
            for i, section in enumerate(content.get('sections', [])):
                heading = section.get('heading', '')
                if query in heading.lower():
                     # Avoid duplicates if title already matched
                    is_duplicate = any(s['id'] == content_id and s['type'] == 'page' for s in suggestions)
                    if not is_duplicate:
                        suggestions.append({
                            'id': content_id,
                            'section_id': i,
                            'type': 'section',
                            'text': f"{content.get('title', 'Page')} > {heading}",
                            'url': url_for('detail_page', content_id=content_id) + f"#section-{i}"
                        })
                        if len(suggestions) >= suggestion_limit:
                             break # Stop if limit reached
            if len(suggestions) >= suggestion_limit:
                 break # Stop outer loop too

    # Simple prefix matching as fallback/alternative (Commented out for now)
    # ... (kept the commented block for reference)

    # Remove potential duplicates by text and return limited results
    unique_suggestions = []
    seen_texts = set()
    for s in suggestions:
        if s['text'] not in seen_texts:
            unique_suggestions.append(s)
            seen_texts.add(s['text'])
        if len(unique_suggestions) >= suggestion_limit:
            break

    return jsonify(unique_suggestions[:suggestion_limit])
# --- END NEW ---

def generate_ai_response(query, context="", context_sources=[]):
    """Generate a response using Ollama, instructing it to cite sources. Enhanced with retry and streaming support."""
    start_time = time.time()
    prompt_instruction = (
        "Answer the following query based *only* on the provided context. "
        "Cite the source document ID for information you use by adding `[Source: document_id]` immediately after the relevant sentence or paragraph. "
        "If the context doesn't provide an answer, say so."
    )
    full_prompt = f"{prompt_instruction}\n\nCONTEXT:\n---\n{context}\n---\n\nQUERY:\n{query}"
    
    # Log the request details (excluding potentially large context)
    log_payload = {
        "model": OLLAMA_MODEL,
        "prompt_start": full_prompt[:300] + "..." if len(full_prompt) > 300 else full_prompt,
        "stream": False
    }
    logger.info(f"Sending request to Ollama ({OLLAMA_ENDPOINT}) with payload: {log_payload}")
    
    max_retries = 2
    for attempt in range(max_retries):
        try:
            response = requests.post(
                OLLAMA_ENDPOINT,
                json={
                    "model": OLLAMA_MODEL,
                    "prompt": full_prompt,
                    "stream": False
                },
                timeout=90 # Increased timeout
            )
            
            # Log response status and basic info
            response_time = time.time() - start_time
            logger.info(f"Ollama response received. Status: {response.status_code}, Time: {response_time:.2f}s")
            
            response.raise_for_status() # Raise HTTPError for bad responses (4xx or 5xx)
            
            response_data = response.json()
            # Log first few chars of raw response for debugging structure
            logger.debug(f"Ollama raw response data (start): {str(response_data)[:300]}...")
            
            ai_response_text = response_data.get('response', 'No response generated')
            citation_pattern = r'\[Source:\s*([\w\-_\/]+)\]' # Adjusted pattern to include /
            found_citations = list(set(re.findall(citation_pattern, ai_response_text)))
            valid_citations = [cite for cite in found_citations if cite in context_sources]
            if not valid_citations and found_citations:
                logger.warning(f"LLM cited sources not in context: {found_citations}")
                valid_citations = found_citations
            cleaned_response_text = re.sub(citation_pattern, '', ai_response_text).strip()
            response_time = time.time() - start_time
            logger.info(f"Ollama response received in {response_time:.2f}s. Citations found: {valid_citations}")
            return cleaned_response_text, valid_citations
        except requests.exceptions.Timeout:
            logger.error(f"Timeout calling Ollama API ({OLLAMA_ENDPOINT}) after 90 seconds.")
            if attempt < max_retries - 1:
                logger.info(f"Retrying Ollama API call (Attempt {attempt + 2}/{max_retries})...")
                time.sleep(2 * (attempt + 1)) # Exponential backoff
                start_time = time.time() # Reset timer for retry
                continue
            return "Sorry, the AI assistant backend timed out. Please try again later.", []
        except requests.exceptions.RequestException as e:
            logger.error(f"Error calling Ollama API ({OLLAMA_ENDPOINT}): {e}")
            if attempt < max_retries - 1:
                logger.info("Retrying Ollama API call...")
                time.sleep(2)
                continue
            return "Sorry, I couldn't connect to the AI assistant backend. Please try again later.", []
        except Exception as e:
            logger.error(f"Error processing Ollama response: {e}")
            return "Sorry, there was an internal error generating the response.", []

def _build_context_for_ai(query):
    """Searches content and builds a context string for the AI. Enhanced with more context and deduplication."""
    search_results = search_content(query)
    context_str = ""
    context_source_ids = []
    if search_results:
        context_parts = []
        for result in search_results[:5]:  # Use top 5 results for context
            content_id = result['id']
            content = get_content_by_id(content_id)
            if content:
                if content_id not in context_source_ids:
                    context_source_ids.append(content_id)
                context_header = f"Source Document ID: {content_id}\nTitle: {content.get('title', '')}\n"
                if result.get('type') == 'section' and result.get('section_id') is not None:
                    try:
                        section = content['sections'][result['section_id']]
                        section_text = re.sub(r'<[^>]+>', '', section.get('content', ''))
                        context_parts.append(f"{context_header}Section: {section.get('heading', '')}\nContent: {section_text[:700]}...")
                    except (IndexError, KeyError) as e:
                        logger.warning(f"Could not find section {result.get('section_id')} in {content_id}: {e}")
                        context_parts.append(f"{context_header}Description: {content.get('description', '')[:700]}...")
                else:
                    context_parts.append(f"{context_header}Description: {content.get('description', '')[:700]}...")
        if context_parts:
            context_str = "\n\n".join(context_parts)
            logger.info(f"Built context for query '{query}' using sources: {context_source_ids}")
        else:
            logger.info(f"No context parts generated for query '{query}' despite search results.")
    else:
        logger.info(f"No search results found for query '{query}' to build context.")
    return context_str, context_source_ids

# --- Custom Jinja Filters ---
@app.template_filter('slice')
def slice_filter(iterable, start, end=None, step=None):
    """Slices an iterable based on start, end, and step parameters."""
    if end is None:
        end = len(iterable)
    if step is None:
        step = 1
    return list(iterable)[start:end:step]

@app.template_filter('slice_into_categories')
def slice_into_categories(items, num_categories=3):
    """Divides a list of items into a specified number of sublists (categories)."""
    if not items:
        return [[] for _ in range(num_categories)]
    if num_categories <= 0:
        logger.warning(f"slice_into_categories called with num_categories <= 0 ({num_categories}). Returning single list.")
        return [list(items)]
    items_list = list(items)
    items_per_category = math.ceil(len(items_list) / num_categories)
    categories = []
    if items_per_category > 0:
        for i in range(0, len(items_list), items_per_category):
            categories.append(items_list[i: i + items_per_category])
    while len(categories) < num_categories:
        categories.append([])
    return categories

# --- Context Processors ---
@app.context_processor
def inject_current_year():
    """Inject the current year into all templates."""
    return {'current_year': datetime.datetime.now().year}

@app.context_processor
def inject_sidebar_structure():
    """Dynamically builds and injects the sidebar structure into templates."""
    content_files = load_content_files()
    structure = {
        'getting_started': {'title': 'Getting Started', 'links': [], 'order': 1},
        'apis': {'title': 'APIs', 'links': [], 'order': 2},
        'concepts': {'title': 'Concepts', 'links': [], 'order': 3},
        'blog': {'title': 'Blog', 'links': [], 'order': 4},
        'other': {'title': 'Miscellaneous', 'links': [], 'order': 99}
    }
    for content_id, content_data in content_files.items():
        title = content_data.get('title', 'Untitled')
        parts = content_id.split('/', 1)
        category_slug = parts[0] if len(parts) > 1 else 'other'
        if category_slug not in structure:
            logger.warning(f"Content ID '{content_id}' belongs to an unknown category '{category_slug}'. Placing in 'Miscellaneous'.")
            category_slug = 'other'
        structure[category_slug]['links'].append({
            'text': title,
            'href': url_for('detail_page', content_id=content_id),
            'content_id': content_id
        })
    for category in structure.values():
        category['links'].sort(key=lambda x: x['text'])
    sorted_structure = dict(sorted(structure.items(), key=lambda item: item[1]['order']))
    return {'sidebar_structure': sorted_structure}

# --- Routes ---
@app.route('/')
def index():
    """Render the home page."""
    content_metadata = get_all_content_metadata()
    return render_template('pages/index.html', 
                          content_metadata=content_metadata, 
                          active_page_id='index',
                          videos_by_id=videos_by_id)

@app.route('/category/<category_slug>')
def show_category_page(category_slug):
    """Display a page listing articles for a specific category."""
    sidebar_structure = inject_sidebar_structure()['sidebar_structure']
    category_info = sidebar_structure.get(category_slug)
    active_page_id = f"category_{category_slug}"
    if category_info:
        return render_template('pages/category_page.html',
                category_title=category_info['title'],
                links=category_info['links'],
                active_page_id=active_page_id
            )
        return render_template('pages/404.html', active_page_id=active_page_id), 404

@app.route('/<path:content_id>')
def detail_page(content_id):
    content = get_content_by_id(content_id)
    if not content:
        logger.warning(f"Content not found for ID: {content_id}")
        abort(404)
    # Use the new generic template for all content types
    logger.info(f"Rendering content ID '{content_id}' using template 'pages/content_detail.html'")
    return render_template('pages/content_detail.html', content=content, active_page_id=content_id, videos_by_id=videos_by_id)

@app.route('/search')
def search():
    """Handle search requests."""
    query = request.args.get('q', '')
    results = search_content(query)
    return render_template('pages/search_results.html', query=query, results=results, active_page_id='search')

@app.route('/api/search', methods=['GET'])
def api_search():
    """API endpoint for search."""
    query = request.args.get('q', '')
    results = search_content(query)
    return jsonify(results)

@app.route('/api/ai-assistant', methods=['POST'])
def ai_assistant():
    """API endpoint for AI assistant responses."""
    data = request.json or {}
    query = data.get('query', '')
    context_str, context_source_ids = _build_context_for_ai(query)
    if not query:
        return jsonify({'error': 'No query provided'}), 400
    response_text, citations = generate_ai_response(query, context_str, context_source_ids)
    return jsonify({'response': response_text, 'citations': citations})

@app.route('/ai-assistant')
def ai_assistant_page():
    """Render the AI assistant interface."""
    return render_template('layout/base.html')

@app.route('/api/content/<content_id>', methods=['GET'])
def get_content(content_id):
    """API endpoint to get content by ID."""
    content = get_content_by_id(content_id)
    if content:
        return jsonify(content)
    return jsonify({'error': 'Content not found'}), 404

@app.route('/api/feedback', methods=['POST'])
def submit_feedback():
    """API endpoint to submit feedback on AI responses."""
    data = request.json or {}
    query = data.get('query', '')
    feedback = data.get('feedback', '')
    query_type = data.get('query_type', 'technical')
    if not query or not feedback:
        return jsonify({'error': 'Missing required fields'}), 400
    if 'user_feedback_store' not in globals():
        global user_feedback_store
        user_feedback_store = defaultdict(list)
    user_feedback_store[query_type].append({
        'query': query,
        'feedback': feedback,
        'timestamp': time.time()
    })
    total_feedback = sum(len(feedback_list) for feedback_list in user_feedback_store.values())
    if total_feedback >= 10:
        logger.info("Enough feedback collected to evolve prompts (implement logic here).")
    return jsonify({'status': 'success'})

@app.route('/api/mcp/query', methods=['POST'])
def mcp_query():
    """API endpoint for MCP AI Knowledge Base access."""
    auth_header = request.headers.get('Authorization')
    if not auth_header or auth_header != f"Bearer {MCP_API_KEY}":
        return jsonify({'error': 'Unauthorized access'}), 401
    data = request.json or {}
    query_text = data.get('query', '')
    context_str, context_source_ids = _build_context_for_ai(query_text)
    manual_context = data.get('context', '')
    if manual_context:
        if context_str:
            context_str += "\n\n---\n\nAdditional Context Provided:\n" + manual_context
        else:
            context_str = manual_context
    response_format = data.get('format', 'text')
    if not query_text:
        return jsonify({'error': 'No query provided'}), 400
    response_text, citations = generate_ai_response(query_text, context_str, context_source_ids)
    if response_format == 'json':
        try:
            json_match = re.search(r'```json\s*([\s\S]*?)\s*```', response_text)
            if json_match:
                json_content = json_match.group(1)
                response_data = json.loads(json_content)
            else:
                response_data = {"answer": response_text}
            return jsonify({
                'query': query_text,
                'response': response_data,
                'citations': citations,
                'format': 'json'
            })
        except Exception as e:
            logger.error(f"Error formatting JSON response: {e}")
            return jsonify({
                'query': query_text,
                'response': {'answer': response_text},
                'citations': citations,
                'format': 'text',
                'error': 'Failed to parse JSON from response'
            })
    elif response_format == 'markdown':
        return jsonify({
            'query': query_text,
            'response': response_text,
            'citations': citations,
            'format': 'markdown'
        })
    else:
        return jsonify({
            'query': query_text,
            'response': response_text,
            'citations': citations,
            'format': 'text'
        })

@app.route('/dashboard')
def dashboard():
    """Render the customizable user dashboard."""
    # Placeholder for fetching user-specific dashboard layout/widgets later
    # TODO: Load/save widget order per user
    widgets = [
        {'id': 'welcome', 'title': 'Welcome', 'content': 'Your personal KB dashboard. Drag me around!'},
        {'id': 'recent', 'title': 'Recent Articles', 'content': 'Placeholder for recent content.'},
        {'id': 'saved', 'title': 'Saved Searches', 'content': 'Placeholder for saved searches.'},
        {'id': 'fulfillment', 'title': 'Fulfillment Service Status', 
         'content': 'Conceptually uses data from <code>admin_rest_fulfillment_service.json</code>. <br> <img src="/static/svg/light-bulb.svg" alt="Idea" class="inline h-4 w-4"> Status: OK'}
    ]
    return render_template('pages/dashboard.html', active_page_id='dashboard', widgets=widgets)

@app.route('/api/dashboard/layout', methods=['POST'])
def save_dashboard_layout():
    """API endpoint to save the user's dashboard widget order."""
    data = request.json
    widget_order = data.get('order')
    
    if not widget_order or not isinstance(widget_order, list):
        logger.warning(f"Received invalid dashboard layout data: {data}")
        return jsonify({'status': 'error', 'message': 'Invalid data format'}), 400
        
    # TODO: Persist the widget_order for the logged-in user (e.g., database)
    # For now, just log it for demonstration
    logger.info(f"Received updated dashboard layout for user (placeholder): {widget_order}")
    
    # Simulate successful save
    return jsonify({'status': 'success', 'message': 'Layout saved (placeholder)'})

@app.errorhandler(404)
def page_not_found(e):
    logger.warning(f"404 Not Found: {request.path}")
    return render_template('pages/404.html'), 404

# --- SocketIO Event Handlers ---
@socketio.on('connect')
def handle_connect():
    sid = request.sid
    # Assign a simple temporary user ID/name for demonstration
    # In a real app, this would come from session/authentication
    user_info = {'id': str(uuid.uuid4())[:8], 'name': f'User_{str(uuid.uuid4())[:4]}'}
    connected_users[sid] = user_info
    logger.info(f"Client connected: {sid}, User: {user_info['name']}")
    # Emit the current user list to all clients
    emit('update_user_list', list(connected_users.values()), broadcast=True)
    # Emit user info back to the connecting client
    emit('your_info', user_info)

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    user_info = connected_users.pop(sid, None)
    if user_info:
        logger.info(f"Client disconnected: {sid}, User: {user_info['name']}")
        # Emit the updated user list to all remaining clients
        emit('update_user_list', list(connected_users.values()), broadcast=True)
    else:
        logger.info(f"Client disconnected: {sid} (user info not found)")

# --- End SocketIO Event Handlers ---

# --- ToS Acceptance API Routes ---
@app.route('/api/user_status')
def get_user_status():
    """Check if the user (session) has accepted the ToS."""
    # In a real app, check authenticated user status
    accepted = session.get('tos_accepted', False)
    logger.debug(f"Checking ToS status for session: {accepted}")
    return jsonify({'tos_accepted': accepted})

@app.route('/api/accept_tos', methods=['POST'])
def accept_tos():
    """Mark the user (session) as having accepted the ToS."""
    # In a real app, associate this with the authenticated user ID
    session['tos_accepted'] = True
    logger.info(f"ToS accepted for session: {session.sid if hasattr(session, 'sid') else 'N/A'}") # session.sid might not be reliable depending on session type
    return jsonify({'status': 'success'})
# --- End ToS Acceptance API Routes ---

if __name__ == '__main__':
    print("CWD:", os.getcwd())
    print("TEMPLATE FOLDER:", os.path.abspath('../templates')) # Adjusted path relative to app.py
    print("INDEX EXISTS:", os.path.exists('../templates/pages/index.html')) # Adjusted path
    logger.info("Starting Flask-SocketIO server...")
    # app.run(host='0.0.0.0', port=5001, debug=True) # Original Flask runner
    socketio.run(app, host='0.0.0.0', port=5001, debug=True)