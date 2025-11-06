import os
import json
import re
from flask import Flask, render_template, request, jsonify, url_for, abort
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

# Setup logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                   handlers=[logging.StreamHandler()])

logger = logging.getLogger(__name__)

# --- File Logging Setup ---
try:
    log_dir = Path(__file__).parent / 'logs'
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / 'kb_app.log'
    # Rotate logs: 5 files max, 1MB each
    file_handler = RotatingFileHandler(log_file, maxBytes=1024*1024, backupCount=5, encoding='utf-8')
    file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    file_handler.setLevel(logging.INFO)
    # Add the file handler to the root logger
    logging.getLogger('').addHandler(file_handler)
    logger.info("File logging configured successfully.")
except Exception as e:
    logger.error(f"Failed to configure file logging: {e}")
# --- End File Logging Setup ---

app = Flask(__name__, static_folder='../static', template_folder='../templates')
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# Configure Ollama endpoint
OLLAMA_ENDPOINT = os.environ.get('OLLAMA_ENDPOINT', 'http://localhost:11434/api/generate')
OLLAMA_MODEL = os.environ.get('OLLAMA_MODEL', 'llama3:latest')

# Configure MCP API authentication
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
DATA_DIR = Path(__file__).parent.parent / 'data'
VIDEO_METADATA_PATH = os.path.join(os.path.dirname(__file__), '../data', 'media', 'videos', 'videos.json')
if not os.path.exists(VIDEO_METADATA_PATH):
    # Fallback to relative path if running from project root
    VIDEO_METADATA_PATH = os.path.join('data', 'media', 'videos', 'videos.json')

try:
    with open(VIDEO_METADATA_PATH, encoding='utf-8') as f:
        video_metadata = json.load(f)
    videos_by_id = {v['id']: v for v in video_metadata}
except FileNotFoundError:
    logger.error(f"Video metadata file not found at {VIDEO_METADATA_PATH}. Video previews will be unavailable.")
    video_metadata = []
    videos_by_id = {}
except Exception as e:
    logger.error(f"Error loading video metadata: {e}")
    video_metadata = []
    videos_by_id = {}
# --- End Data Directories and Video Metadata ---

# --- Content Loading and Caching ---
@lru_cache(maxsize=1)
def _cached_content_files():
    """Cache wrapper for content files."""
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
    if DATA_DIR.exists():
        # Use rglob to find JSON files in data dir and subdirectories
        for file_path in DATA_DIR.rglob('*.json'):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = json.load(f)
                # Create content_id based on relative path from DATA_DIR
                relative_path = file_path.relative_to(DATA_DIR)
                # Convert path to string, use forward slashes, remove .json suffix
                content_id = str(relative_path.with_suffix('')).replace('\\', '/')
                content_files[content_id] = content
            except json.JSONDecodeError as e:
                logger.error(f"JSON Decode Error loading {file_path}: {e}")
            except Exception as e:
                logger.error(f"Error loading {file_path}: {e}")
    logger.info(f"Loaded {len(content_files)} content files.")
    return content_files

def get_content_by_id(content_id):
    """Get specific content by ID (which includes the path)."""
    # Construct the full path using the content_id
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
# --- End Content Loading and Caching ---

def get_all_content_metadata():
    """Get metadata for all content files, including those in subdirs."""
    metadata = []
    content_files = load_content_files()
    for content_id, content in content_files.items():
        # Skip non-dictionary content (e.g., lists)
        if not isinstance(content, dict):
            logger.warning(f"Skipping content_id {content_id} because content is {type(content)}, not a dictionary")
            continue
            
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
        # Index the title and description
        title = content.get('title', '')
        description = content.get('description', '')
        search_index.append({
            'id': content_id,
            'title': title,
            'description': description,
            'content': f"{title} {description}",
            'type': 'metadata'
        })
        
        # Index each section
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
    """Simple search implementation."""
    if not query or len(query) < 3:
        return []
    
    search_index = create_search_index()
    query = query.lower()
    results = []
    
    for entry in search_index:
        content = entry.get('content', '').lower()
        title = entry.get('title', '').lower()
        
        # Simple relevance scoring
        relevance = 0
        if query in title:
            relevance += 3
        if query in content:
            relevance += 1
        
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
    
    # Sort by relevance
    results.sort(key=lambda x: x['relevance'], reverse=True)
    return results[:10]  # Limit to top 10 results

def generate_ai_response(query, context="", context_sources=[]):
    """Generate a response using Ollama, instructing it to cite sources."""
    start_time = time.time()
    
    # Simple Prompt Construction
    prompt_instruction = ("Answer the following query based *only* on the provided context. "
                          "Cite the source document ID for information you use by adding `[Source: document_id]` immediately after the relevant sentence or paragraph. "
                          "If the context doesn't provide an answer, say so.")
    
    full_prompt = f"{prompt_instruction}\n\nCONTEXT:\n---\n{context}\n---\n\nQUERY:\n{query}"

    logger.info(f"Sending prompt to Ollama (model: {OLLAMA_MODEL}):\n{full_prompt[:500]}...") # Log truncated prompt

    try:
        response = requests.post(
            OLLAMA_ENDPOINT,
            json={
                "model": OLLAMA_MODEL,
                "prompt": full_prompt,
                "stream": False
            },
            timeout=60 # Increased timeout slightly
        )
        
        response.raise_for_status() # Raise an exception for bad status codes (4xx or 5xx)
            
        response_data = response.json()
        ai_response_text = response_data.get('response', 'No response generated')
        
        # --- Citation Parsing --- 
        # Simple regex to find [Source: some_id_here]
        citation_pattern = r'\[Source:\s*([\w\-_]+)\]'
        found_citations = list(set(re.findall(citation_pattern, ai_response_text)))
        
        # Optional: Filter citations to only those provided in context_sources if needed
        valid_citations = [cite for cite in found_citations if cite in context_sources]
        if not valid_citations and found_citations:
             logger.warning(f"LLM cited sources not in context: {found_citations}")
             # Decide policy: keep all found, or none? Keeping all for now.
             valid_citations = found_citations 
        
        # Optional: Remove citation tags from the response text sent to the user
        cleaned_response_text = re.sub(citation_pattern, '', ai_response_text).strip()
        # --- End Citation Parsing ---
        
        # Calculate response time
        response_time = time.time() - start_time
        logger.info(f"Ollama response received in {response_time:.2f}s. Citations found: {valid_citations}")
            
        return cleaned_response_text, valid_citations # Return text and citations

    except requests.exceptions.RequestException as e:
        logger.error(f"Error calling Ollama API ({OLLAMA_ENDPOINT}): {e}")
        return "Sorry, I couldn't connect to the AI assistant backend. Please try again later.", []
    except Exception as e:
        logger.error(f"Error processing Ollama response: {e}")
        return "Sorry, there was an internal error generating the response.", []

# --- Helper Function for AI Context ---

def _build_context_for_ai(query):
    """Searches content and builds a context string for the AI."""
    search_results = search_content(query)
    context_str = ""
    context_source_ids = []
    if search_results:
        context_parts = []
        for result in search_results[:3]: # Use top 3 results for context
            content_id = result['id']
            content = get_content_by_id(content_id)
            if content:
                # Ensure content_id is added even if details extraction fails
                if content_id not in context_source_ids:
                    context_source_ids.append(content_id)
                    
                context_header = f"Source Document ID: {content_id}\nTitle: {content.get('title', '')}\n"
                if result.get('type') == 'section' and result.get('section_id') is not None:
                    try:
                        section = content['sections'][result['section_id']]
                        section_text = re.sub(r'<[^>]+>', '', section.get('content', '')) # Strip HTML
                        context_parts.append(f"{context_header}Section: {section.get('heading', '')}\nContent: {section_text[:500]}...") # Limit section length
                    except (IndexError, KeyError) as e:
                        logger.warning(f"Could not find section {result.get('section_id')} in {content_id}: {e}")
                        # Fallback: Use description if section fails
                        context_parts.append(f"{context_header}Description: {content.get('description', '')[:500]}...") 
                else:
                     # Fallback: Use description if it's not a section result or section missing
                    context_parts.append(f"{context_header}Description: {content.get('description', '')[:500]}...") 
        
        if context_parts:
            context_str = "\n\n".join(context_parts)
            logger.info(f"Built context for query '{query}' using sources: {context_source_ids}")
        else:
            logger.info(f"No context parts generated for query '{query}' despite search results.")
    else:
         logger.info(f"No search results found for query '{query}' to build context.")
         
    return context_str, context_source_ids

# --- End Helper Function ---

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
        return [[] for _ in range(num_categories)] # Return empty lists if input is empty
    
    # Prevent division by zero or negative categories
    if num_categories <= 0:
        logger.warning(f"slice_into_categories called with num_categories <= 0 ({num_categories}). Returning single list.")
        return [list(items)] 
        
    items_list = list(items) # Ensure it's a list
    items_per_category = math.ceil(len(items_list) / num_categories)
    
    categories = []
    if items_per_category > 0:
        for i in range(0, len(items_list), items_per_category):
            categories.append(items_list[i : i + items_per_category])
            
    # Ensure we always return num_categories lists, even if some are empty
    while len(categories) < num_categories:
        categories.append([])
        
    return categories

# --- End Custom Jinja Filters ---

# --- Context Processors ---

@app.context_processor
def inject_current_year():
    """Inject the current year into all templates."""
    return {'current_year': datetime.datetime.now().year}

@app.context_processor
def inject_sidebar_structure():
    """Dynamically builds and injects the sidebar structure into templates."""
    content_files = load_content_files() # Load all content including subdirs
    
    # Define base categories (could also be loaded from a config)
    structure = {
        'getting_started': {'title': 'Getting Started', 'links': [], 'order': 1},
        'apis': {'title': 'APIs', 'links': [], 'order': 2},
        'concepts': {'title': 'Concepts', 'links': [], 'order': 3},
        'blog': {'title': 'Blog', 'links': [], 'order': 4},
        # Add other known top-level categories here
        'other': {'title': 'Miscellaneous', 'links': [], 'order': 99} # Catch-all
    }
    
    for content_id, content_data in content_files.items():
        # Skip non-dictionary content (e.g., lists)
        if not isinstance(content_data, dict):
            logger.warning(f"Skipping content_id {content_id} in sidebar because content is {type(content_data)}, not a dictionary")
            continue
            
        title = content_data.get('title', 'Untitled')
        # Determine category from the first part of the content_id (directory)
        parts = content_id.split('/', 1)
        category_slug = parts[0] if len(parts) > 1 else 'other'
        
        if category_slug not in structure:
             # Optionally create new categories on the fly or log a warning
             logger.warning(f"Content ID '{content_id}' belongs to an unknown category '{category_slug}'. Placing in 'Miscellaneous'.")
             category_slug = 'other' # Fallback to 'other'
             # Or dynamically add: structure[category_slug] = {'title': category_slug.replace('_',' ').title(), 'links': [], 'order': 50}

        # Add content_id to link data for comparison in template
        structure[category_slug]['links'].append({
            'text': title,
            'href': url_for('detail_page', content_id=content_id),
            'content_id': content_id 
        })
        
    # Sort links within each category alphabetically by text
    for category in structure.values():
        category['links'].sort(key=lambda x: x['text'])
        
    # Sort categories by the defined order
    sorted_structure = dict(sorted(structure.items(), key=lambda item: item[1]['order']))

    return {'sidebar_structure': sorted_structure}

# --- End Context Processors ---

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
    # Get structure from context processor (simulating app context)
    sidebar_structure = inject_sidebar_structure()['sidebar_structure'] 
    category_info = sidebar_structure.get(category_slug)
    active_page_id = f"category_{category_slug}" # Generate an ID for the category page itself
    if category_info:
        return render_template(
            'pages/category_page.html',
            category_title=category_info['title'],
            links=category_info['links'],
            active_page_id=active_page_id, # Pass category ID
            videos_by_id=videos_by_id
        )
    # Pass category ID even for 404 to avoid template errors if sidebar logic expects it
    return render_template('pages/404.html', active_page_id=active_page_id, videos_by_id=videos_by_id), 404

@app.route('/<path:content_id>')
def detail_page(content_id):
    content = get_content_by_id(content_id)
    if not content:
        abort(404)
    return render_template('pages/detail.html', content=content, active_page_id=content_id, videos_by_id=videos_by_id)

@app.route('/search')
def search():
    """Handle search requests."""
    query = request.args.get('q', '')
    results = search_content(query)
    return render_template('pages/search_results.html', query=query, results=results, active_page_id='search', videos_by_id=videos_by_id) # Pass specific ID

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
    # Build context using the helper function
    context_str, context_source_ids = _build_context_for_ai(query)
    
    if not query:
        return jsonify({'error': 'No query provided'}), 400
    
    # Generate the AI response with the enhanced context and source tracking
    response_text, citations = generate_ai_response(query, context_str, context_source_ids)
    
    return jsonify({'response': response_text, 'citations': citations})

@app.route('/ai-assistant')
def ai_assistant_page():
    """Render the AI assistant interface."""
    # This route might become redundant if the chat is always in base.html
    # For now, keep it, but it might just render base.html without specific context
    # Or redirect to '/'?
    # return render_template('ai_assistant.html') 
    return render_template('layout/base.html', videos_by_id=videos_by_id) # Render base which now includes the chat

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

    # Use a global feedback store if prompt_engineer is not defined
    # This is a fallback in case prompt_engineer is not available
    # You can later refactor to use a class or persistent storage as needed

    # Initialize feedback store if not present
    if 'user_feedback_store' not in globals():
        global user_feedback_store
        user_feedback_store = defaultdict(list)

    user_feedback_store[query_type].append({
        'query': query,
        'feedback': feedback,
        'timestamp': time.time()
    })

    # Evolve prompts or trigger logic if enough feedback is collected
    total_feedback = sum(len(feedback_list) for feedback_list in user_feedback_store.values())
    if total_feedback >= 10:
        # Placeholder for evolving prompts logic
        # For now, just log or print a message
        logger.info("Enough feedback collected to evolve prompts (implement logic here).")
    return jsonify({'status': 'success'})

@app.route('/api/mcp/query', methods=['POST'])
def mcp_query():
    """API endpoint for MCP AI Knowledge Base access."""
    # Verify API key
    auth_header = request.headers.get('Authorization')
    if not auth_header or auth_header != f"Bearer {MCP_API_KEY}":
        return jsonify({'error': 'Unauthorized access'}), 401
    
    data = request.json or {}
    query_text = data.get('query', '')
    # Build context from search using the helper function
    context_str, context_source_ids = _build_context_for_ai(query_text)
    
    # Optionally append manually provided context if any
    manual_context = data.get('context', '')
    if manual_context:
        if context_str: # Add separator if search context exists
            context_str += "\n\n---\n\nAdditional Context Provided:\n" + manual_context
        else: # Otherwise, just use manual context
            context_str = manual_context 
            # Note: context_source_ids will be empty if only manual context is used
    
    response_format = data.get('format', 'text')  # text, json, markdown
    
    if not query_text:
        return jsonify({'error': 'No query provided'}), 400
    
    # Generate the AI response with the enhanced context and source tracking
    response_text, citations = generate_ai_response(query_text, context_str, context_source_ids)
    
    # Format the response based on the requested format
    if response_format == 'json':
        try:
            # Attempt to parse any JSON in the response
            import re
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
        # Default text format
        return jsonify({
            'query': query_text,
            'response': response_text,
            'citations': citations,
            'format': 'text'
        })

@app.errorhandler(404)
def page_not_found(e):
    logger.warning(f"404 Not Found: {request.path}")
    return render_template('pages/404.html', videos_by_id=videos_by_id), 404

if __name__ == '__main__':
    # Use 0.0.0.0 to make it accessible on the network
    # Set debug=True for development (auto-reloads, provides debugger)
    print("CWD:", os.getcwd())
    print("TEMPLATE FOLDER:", os.path.abspath('templates'))
    print("INDEX EXISTS:", os.path.exists('templates/pages/index.html'))
    app.run(host='0.0.0.0', port=5001, debug=True) 