"""
Advanced Prompt Engineering Module for Dawn of Anarchy Knowledge Base

This module provides sophisticated prompt engineering capabilities,
including prompt pattern detection, automatic prompt improvement, and
context-aware response formatting.
"""

import re
import json
import time
import os
from pathlib import Path
import logging
from collections import defaultdict, Counter

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class PromptEngineer:
    """
    Responsible for analyzing queries, generating optimized prompts,
    and evolving prompts based on user feedback and performance metrics.
    """
    
    def __init__(self):
        # Initialize prompt templates for different query types
        self.prompt_templates = {
            'technical': (
                "You are a Dawn of Anarchy API expert assistant. "
                "Answer the following technical question with precise, accurate information. "
                "Use code examples where appropriate, and focus on practical implementation details.\n\n"
                "QUESTION: {query}\n\n"
                "CONTEXT: {context}\n\n"
                "Respond in a clear, direct manner with technically accurate information."
            ),
            'conceptual': (
                "You are a Dawn of Anarchy knowledge base assistant. "
                "Explain the following concept in clear, accessible terms. "
                "Focus on helping the user understand the fundamental ideas and their practical applications.\n\n"
                "QUESTION: {query}\n\n"
                "CONTEXT: {context}\n\n"
                "Provide a thorough but accessible explanation that builds understanding."
            ),
            'conversational': (
                "You are a friendly Dawn of Anarchy assistant. "
                "Respond to the following in a helpful, conversational manner. "
                "Be concise but thorough in your response.\n\n"
                "MESSAGE: {query}\n\n"
                "CONTEXT: {context}\n\n"
                "Respond in a friendly, helpful tone while providing accurate information."
            )
        }
        
        # Track interactions for performance analysis
        self.interactions = []
        
        # Store user feedback for prompt improvement
        self.user_feedback = defaultdict(list)
        
        # Load evolved prompts if available
        self.load_evolved_prompts()
    
    def load_evolved_prompts(self):
        """Load any previously evolved prompt templates from disk."""
        try:
            prompts_path = os.path.join(os.path.dirname(__file__), 'data', 'evolved_prompts.json')
            if os.path.exists(prompts_path):
                with open(prompts_path, 'r') as f:
                    evolved_prompts = json.load(f)
                    # Update templates with evolved versions
                    for query_type, prompt in evolved_prompts.items():
                        if query_type in self.prompt_templates:
                            self.prompt_templates[query_type] = prompt
        except Exception as e:
            print(f"Error loading evolved prompts: {e}")
    
    def save_evolved_prompts(self):
        """Save the current prompt templates to disk."""
        try:
            data_dir = os.path.join(os.path.dirname(__file__), 'data')
            if not os.path.exists(data_dir):
                os.makedirs(data_dir)
                
            prompts_path = os.path.join(data_dir, 'evolved_prompts.json')
            with open(prompts_path, 'w') as f:
                json.dump(self.prompt_templates, f, indent=2)
        except Exception as e:
            print(f"Error saving evolved prompts: {e}")
    
    def analyze_query(self, query):
        """
        Analyze the user's query to determine its type and characteristics.
        
        Args:
            query (str): The user's query string
            
        Returns:
            dict: Analysis of the query including primary_type and other attributes
        """
        query = query.lower()
        
        # Define intent detection patterns
        technical_patterns = ["how to", "syntax", "example", "code", "function", "method", "api", "parameter", "return", "value", "object", "class", "import"]
        conceptual_patterns = ["what is", "explain", "describe", "concept", "understand", "meaning", "purpose", "why", "difference between"]
        conversational_patterns = ["hello", "hi", "hey", "thanks", "thank you", "appreciate", "opinion", "think", "feel", "best", "recommend"]
        
        # Count matches for each type
        technical_count = sum(1 for pattern in technical_patterns if pattern in query)
        conceptual_count = sum(1 for pattern in conceptual_patterns if pattern in query)
        conversational_count = sum(1 for pattern in conversational_patterns if pattern in query)
        
        # Determine primary query type
        if technical_count > conceptual_count and technical_count > conversational_count:
            primary_type = 'technical'
        elif conceptual_count > technical_count and conceptual_count > conversational_count:
            primary_type = 'conceptual'
        else:
            primary_type = 'conversational'
        
        # Detect query complexity
        words = query.split()
        complexity = 'complex' if len(words) > 15 else 'simple'
        
        # Detect other query characteristics
        has_question_mark = '?' in query
        is_direct_question = has_question_mark and any(query.startswith(w) for w in ["what", "how", "why", "when", "where", "can", "does", "do", "is", "are"])
        
        return {
            'primary_type': primary_type,
            'complexity': complexity,
            'is_direct_question': is_direct_question,
            'has_technical_elements': technical_count > 0,
            'has_conceptual_elements': conceptual_count > 0,
            'has_conversational_elements': conversational_count > 0,
            'technical_score': technical_count,
            'conceptual_score': conceptual_count,
            'conversational_score': conversational_count
        }
    
    def generate_prompt(self, query, context=None, query_analysis=None):
        """
        Generate an optimized prompt for the LLM based on query analysis.
        
        Args:
            query (str): The user's original query
            context (str, optional): Additional context information
            query_analysis (dict, optional): Pre-computed query analysis
            
        Returns:
            str: The optimized prompt for the LLM
        """
        # Analyze the query if analysis wasn't provided
        if not query_analysis:
            query_analysis = self.analyze_query(query)
        
        # Select the appropriate prompt template
        primary_type = query_analysis['primary_type']
        prompt_template = self.prompt_templates[primary_type]
        
        # Format the prompt with the query and context
        if not context:
            context = "No additional context provided."
        
        return prompt_template.format(query=query, context=context)
    
    def record_interaction(self, query, prompt, response, response_time):
        """
        Record details about an interaction for later analysis.
        
        Args:
            query (str): The original user query
            prompt (str): The generated prompt
            response (str): The LLM's response
            response_time (float): Time taken to generate the response
        """
        self.interactions.append({
            'timestamp': time.time(),
            'query': query,
            'prompt': prompt,
            'response': response,
            'response_time': response_time,
            'prompt_length': len(prompt),
            'response_length': len(response)
        })
        
        # Trim interaction history if it gets too large
        if len(self.interactions) > 1000:
            self.interactions = self.interactions[-1000:]
    
    def evolve_prompts(self):
        """
        Analyze interaction data and feedback to improve prompt templates.
        This is a simplified implementation that would be expanded with 
        more sophisticated analysis in a production environment.
        """
        # Group feedback by query type
        for query_type, feedback_list in self.user_feedback.items():
            if len(feedback_list) < 5:
                continue  # Skip if not enough feedback
                
            # Calculate positive feedback ratio
            positive_count = sum(1 for item in feedback_list if item['feedback'] == 'positive')
            total_count = len(feedback_list)
            positive_ratio = positive_count / total_count if total_count > 0 else 0
            
            # If the positive ratio is low, try to improve the prompt
            if positive_ratio < 0.7 and query_type in self.prompt_templates:
                # Simple prompt evolution - add more specific instructions
                current_prompt = self.prompt_templates[query_type]
                
                if query_type == 'technical':
                    self.prompt_templates[query_type] = current_prompt + "\n\nEnsure your answer is technically precise and include specific code examples where relevant."
                
                elif query_type == 'conceptual':
                    self.prompt_templates[query_type] = current_prompt + "\n\nUse analogies and comparisons to help explain complex concepts in an accessible way."
                
                elif query_type == 'conversational':
                    self.prompt_templates[query_type] = current_prompt + "\n\nKeep your response concise and friendly while providing helpful information."
                
                # Save the evolved prompts
                self.save_evolved_prompts()
        
        # Clear processed feedback
        self.user_feedback = defaultdict(list)

# Example usage patterns (can be imported and used in app.py)
"""
# Initialize
prompt_engineer = PromptEngineer()

# Analyze a query
analysis = prompt_engineer.analyze_query("How do I implement authentication with the API?")

# Generate optimized prompt
enhanced_prompt = prompt_engineer.generate_prompt(
    "How do I implement authentication with the API?", 
    context="User has been asking about OAuth2"
)

# Record interaction data
prompt_engineer.record_interaction(
    query="How do I implement authentication with the API?",
    prompt=enhanced_prompt,
    response="Here's how to implement authentication...",
    response_time=1.25
)

# Over time, evolve prompts
prompt_engineer.evolve_prompts()
""" 