#!/usr/bin/env python3
"""
ING Bank SEO App - Complete Multi-Agent Sub-Intent System
Full implementation with iterative content optimization and stream selection
"""

import os
import json
import asyncio
import logging
import re
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

import httpx
import feedparser
from fasthtml.common import *
from monsterui.all import *

# Azure AI imports
from azure.ai.inference import ChatCompletionsClient
from azure.core.credentials import AzureKeyCredential

# Configuration
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Environment validation
required_env_vars = ["AZURE_AI_ENDPOINT", "AZURE_AI_KEY", "SERPAPI_KEY"]
for var in required_env_vars:
    if not os.getenv(var):
        raise ValueError(f"Missing required environment variable: {var}")

AZURE_AI_ENDPOINT = os.getenv("AZURE_AI_ENDPOINT")
AZURE_AI_KEY = os.getenv("AZURE_AI_KEY")
SERPAPI_KEY = os.getenv("SERPAPI_KEY")

# Initialize Azure AI client
azure_client = ChatCompletionsClient(
    endpoint=f"{AZURE_AI_ENDPOINT}/openai/deployments/gpt-4o",
    credential=AzureKeyCredential(AZURE_AI_KEY)
)

# ING Brand Colors
ING_ORANGE = "#FF6200"
ING_BLUE = "#233142"

# Data storage - simple file-based approach
DATA_DIR = Path("data")
PROMPTS_DIR = Path("prompts")
DATA_DIR.mkdir(exist_ok=True)
PROMPTS_DIR.mkdir(exist_ok=True)
for subdir in ["keywords", "serp_analysis", "competitor_content", "optimization_iterations", "status_files"]:
    (DATA_DIR / subdir).mkdir(exist_ok=True)

# Function to load prompts from files
def load_prompt(filename: str) -> str:
    path = PROMPTS_DIR / filename
    if not path.exists():
        logger.error(f"Missing prompt file: {path}")
        raise FileNotFoundError(f"Prompt file not found: {path}")
    with open(path, 'r') as f:
        return f.read()

# FastHTML App with enhanced Sankey and multi-agent system
app, rt = fast_app(
    hdrs=(
        Script(src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.8.5/d3.min.js"),
        Script(src="https://cdnjs.cloudflare.com/ajax/libs/d3-sankey/0.12.3/d3-sankey.min.js"),
        *Theme.orange.headers(),
        Style(f"""
            body {{
                background-color: white !important;
                color: #000066 !important;
            }}
            .ing-brand-header {{
                background: linear-gradient(135deg, {ING_ORANGE} 0%, #e55a00 100%);
            }}
            .ing-card {{
                border: 1px solid rgba(255, 98, 0, 0.1);
                background-color: white;
                color: #000066;
                transition: all 0.2s ease;
            }}
            .ing-card:hover {{
                border-color: rgba(255, 98, 0, 0.3);
                transform: translateY(-1px);
            }}
            .btn {{
                background-color: {ING_ORANGE};
                color: white;
                border: 1px solid {ING_ORANGE};
            }}
            .btn:hover {{
                background-color: #e55a00;
                color: white;
            }}
            .checkbox {{
                color: #000066;
            }}
            .label {{
                color: #000066 !important;
            }}
            .text-gray-500 {{
                color: #000066 !important;
            }}
            .text-gray-600 {{
                color: #000066 !important;
            }}
            .sankey-container {{
                background: white;
                border-radius: 8px;
                box-shadow: 0 1px 3px rgba(0,0,0,0.1);
                min-height: 600px;
                position: relative;
            }}
            .stream-selector {{
                cursor: pointer;
                transition: all 0.3s ease;
            }}
            .stream-selector:hover {{
                opacity: 0.8;
                transform: scale(1.02);
            }}
            .sub-intent-card {{
                border-left: 4px solid {ING_ORANGE};
                background: white;
                color: #000066;
                transition: all 0.2s ease;
            }}
            .sub-intent-card:hover {{
                transform: translateX(4px);
                box-shadow: 0 4px 8px rgba(255, 98, 0, 0.1);
            }}
            .agent-iteration {{
                border: 2px solid #e5e7eb;
                border-radius: 8px;
                margin: 8px 0;
                padding: 12px;
                transition: all 0.3s ease;
            }}
            .agent-active {{
                border-color: {ING_ORANGE};
                background: white;
                color: #000066;
                box-shadow: 0 4px 12px rgba(255, 98, 0, 0.2);
            }}
            .agent-processing {{
                border-color: #fbbf24;
                background: #fffbeb;
                animation: pulse 2s infinite;
            }}
            .probability-high {{ color: #10b981; font-weight: bold; }}
            .probability-medium {{ color: #f59e0b; font-weight: bold; }}
            .probability-low {{ color: #ef4444; font-weight: bold; }}
            .content-preview {{
                max-height: 200px;
                overflow-y: auto;
                border: 1px solid #e5e7eb;
                border-radius: 6px;
                padding: 12px;
                background: white;
                color: #000066;
            }}
            .export-content {{
                background: #f0fdf4;
                border: 1px solid #10b981;
                border-radius: 8px;
                padding: 16px;
                margin: 12px 0;
            }}
            .alert-success {{
                background-color: #d1fae5;
                border: 1px solid #10b981;
                color: #000066;
                padding: 12px;
                border-radius: 8px;
                margin: 8px 0;
            }}
            .alert-error {{
                background-color: #fee2e2;
                border: 1px solid #ef4444;
                color: #000066;
                padding: 12px;
                border-radius: 8px;
                margin: 8px 0;
            }}
            .alert-warning {{
                background-color: #fef3c7;
                border: 1px solid #f59e0b;
                color: #000066;
                padding: 12px;
                border-radius: 8px;
                margin: 8px 0;
            }}
            @keyframes pulse {{
                0% {{ opacity: 1; }}
                50% {{ opacity: 0.7; }}
                100% {{ opacity: 1; }}
            }}
        """),
        # Complete Enhanced Sankey with clickable streams
        Script("""
            window.createEnhancedSankey = function(sankeyData, containerId) {
                const container = d3.select(containerId);
                container.selectAll('*').remove();

                if (!sankeyData.nodes || sankeyData.nodes.length === 0) {
                    container.append('div')
                        .style('text-align', 'center')
                        .style('padding', '100px')
                        .style('color', 'rgba(128, 128, 128, 0.7)')
                        .html(`
                            <div style="font-size: 48px; margin-bottom: 20px;">📊</div>
                            <h3>Ready for Sub-Intent Analysis</h3>
                            <p>Process workflow to see clickable optimization streams</p>
                        `);
                    return;
                }

                const width = 900;
                const height = 600;
                const format = d3.format(',.0f');

                // D3.js v7 requires a container reference to append an SVG
                const svg = d3.select(containerId).append('svg')
                    .attr('width', width)
                    .attr('height', height)
                    .attr('viewBox', [0, 0, width, height])
                    .style('max-width', '100%')
                    .style('height', 'auto')
                    .style('font', '12px sans-serif');

                const sankey = d3.sankey()
                    .nodeId(d => d.id)
                    .nodeAlign(d3.sankeyJustify)
                    .nodeWidth(20)
                    .nodePadding(40)
                    .extent([[1, 5], [width - 1, height - 5]]);

                const {nodes, links} = sankey({
                    nodes: sankeyData.nodes.map(d => Object.assign({}, d)),
                    links: sankeyData.links.map(d => Object.assign({}, d))
                });

                const colorMap = {
                    'Keywords': '{ING_ORANGE}',
                    'Sub-Intents': '#FFA366',
                    'Content Analysis': '#66B2FF',
                    'AI Overview': '#4CAF50',
                    'Organic Ranking': '#2196F3',
                    'People Also Ask': '#9C27B0'
                };

                // Create gradients for smooth transitions
                const defs = svg.append('defs');
                links.forEach((d, i) => {
                    const gradient = defs.append('linearGradient')
                        .attr('id', `gradient-${i}`)
                        .attr('gradientUnits', 'userSpaceOnUse')
                        .attr('x1', d.source.x1)
                        .attr('x2', d.target.x0);
                    
                    gradient.append('stop')
                        .attr('offset', '0%')
                        .attr('stop-color', colorMap[d.source.id] || 'rgba(128, 128, 128, 0.7)');
                    
                    gradient.append('stop')
                        .attr('offset', '100%')
                        .attr('stop-color', colorMap[d.target.id] || 'rgba(128, 128, 128, 0.7)');
                });

                // Draw clickable links with enhanced interactions
                const link = svg.append('g')
                    .attr('fill', 'none')
                    .attr('stroke-opacity', 0.6)
                    .selectAll('g')
                    .data(links)
                    .join('g')
                    .attr('class', 'stream-selector');

                link.append('path')
                    .attr('d', d3.sankeyLinkHorizontal())
                    .attr('stroke', (d, i) => `url(#gradient-${i})`)
                    .attr('stroke-width', d => Math.max(3, d.width))
                    .style('cursor', 'pointer')
                    .on('click', function(event, d) {
                        // Handle stream selection for optimization
                        const streamType = getStreamType(d.target.id);
                        const probability = Math.round(d.value * 2); // Scale to percentage
                        
                        console.log('🎯 Stream selected:', streamType, d.target.id, probability + '%');
                        
                        // Visual feedback
                        d3.select(this)
                            .transition()
                            .duration(300)
                            .attr('stroke-width', d => Math.max(8, d.width + 5))
                            .transition()
                            .duration(300)
                            .attr('stroke-width', d => Math.max(3, d.width));
                        
                        // Trigger HTMX request to start multi-agent iteration
                        window.selectOptimizationStream(streamType, d, probability);
                    })
                    .on('mouseover', function(event, d) {
                        d3.select(this)
                            .attr('stroke-width', d => Math.max(5, d.width + 3))
                            .attr('stroke-opacity', 0.9);
                            
                        showStreamTooltip(event, d);
                    })
                    .on('mouseout', function(event, d) {
                        d3.select(this)
                            .attr('stroke-width', d => Math.max(3, d.width))
                            .attr('stroke-opacity', 0.6);
                        hideTooltip();
                    });

                // Draw interactive nodes
                const node = svg.append('g')
                    .selectAll('g')
                    .data(nodes)
                    .join('g');

                node.append('rect')
                    .attr('x', d => d.x0)
                    .attr('y', d => d.y0)
                    .attr('height', d => d.y1 - d.y0)
                    .attr('width', d => d.x1 - d.x0)
                    .attr('fill', d => colorMap[d.id] || 'rgba(128, 128, 128, 0.7)')
                    .attr('stroke', '#fff')
                    .attr('stroke-width', 2)
                    .attr('rx', 4);

                // Add labels with better positioning
                node.append('text')
                    .attr('x', d => d.x0 < width / 2 ? d.x1 + 6 : d.x0 - 6)
                    .attr('y', d => (d.y1 + d.y0) / 2)
                    .attr('dy', '0.35em')
                    .attr('text-anchor', d => d.x0 < width / 2 ? 'start' : 'end')
                    .attr('font-weight', 'bold')
                    .attr('font-size', '14px')
                    .attr('fill', 'rgba(128, 128, 128, 0.8)')
                    .text(d => d.id);

                // Stream selection and tooltip functions
                function getStreamType(targetNodeId) {
                    const streamMap = {
                        'AI Overview': 'aio_optimization',
                        'Organic Ranking': 'organic_optimization',
                        'People Also Ask': 'paa_optimization'
                    };
                    return streamMap[targetNodeId] || 'general_optimization';
                }

                function showStreamTooltip(event, d) {
                    const tooltip = d3.select('body').append('div')
                        .attr('class', 'sankey-tooltip')
                        .style('position', 'absolute')
                        .style('background', 'rgba(0, 0, 0, 0.9)')
                        .style('color', 'white')
                        .style('padding', '12px')
                        .style('border-radius', '6px')
                        .style('font-size', '12px')
                        .style('z-index', '1000')
                        .style('pointer-events', 'none')
                        .style('opacity', 0);

                    const streamType = getStreamType(d.target.id);
                    const probability = Math.round(d.value * 2);
                    const description = getStreamDescription(streamType);
                    
                    tooltip.html(`
                        <div style="font-weight: bold; margin-bottom: 8px;">
                            🎯 Click to Optimize: ${d.target.id}
                        </div>
                        <div style="margin-bottom: 6px;">
                            Success Probability: ${probability}%
                        </div>
                        <div style="font-size: 10px; opacity: 0.9;">
                            ${description}
                        </div>
                    `);

                    tooltip
                        .style('left', (event.pageX + 10) + 'px')
                        .style('top', (event.pageY - 10) + 'px')
                        .transition()
                        .duration(200)
                        .style('opacity', 1);
                }

                function hideTooltip() {
                    d3.selectAll('.sankey-tooltip').remove();
                }

                function getStreamDescription(streamType) {
                    const descriptions = {
                        'aio_optimization': 'Trigger AI Overview optimization agents - 3 iterations of content analysis and rewriting',
                        'organic_optimization': 'Launch organic ranking improvement agents - SEO structure and authority optimization',
                        'paa_optimization': 'Activate People Also Ask content agents - Question-answer format optimization'
                    };
                    return descriptions[streamType] || 'General content optimization';
                }

                console.log('✅ Enhanced Sankey with stream selection created');
            };

            // Stream selection handler
            window.selectOptimizationStream = function(streamType, linkData, probability) {
                console.log('🚀 Selected optimization stream:', streamType, linkData.target.id, probability + '%');
                
                // Show processing indicator
                const agentWorkspace = document.getElementById('agent-workspace');
                if (agentWorkspace) {
                    agentWorkspace.innerHTML = `
                        <div class="text-center py-12">
                            <div class="loading loading-spinner loading-lg text-primary mb-4"></div>
                            <h4 class="text-lg font-bold mb-2">Launching ${linkData.target.id} Agents</h4>
                            <p style="color: rgba(128, 128, 128, 0.8);">Starting ${probability}% probability optimization...</p>
                        </div>
                    `;
                }
                
                // Trigger HTMX request to start multi-agent iteration
                htmx.ajax('POST', '/api/select-stream', {
                    values: {
                        stream_type: streamType,
                        target_node: linkData.target.id,
                        probability_score: probability,
                        source_node: linkData.source.id
                    },
                    target: '#agent-workspace',
                    swap: 'innerHTML'
                });
            };
        """)
    )
)

# Banking keywords and RSS feeds
BANKING_KEYWORDS = [
    "online banking", "mobile banking", "digital banking", "savings account",
    "mortgage rates", "personal loan", "business banking", "investment banking",
    "credit card", "financial planning", "retirement planning", "insurance",
    "foreign exchange", "wealth management", "corporate banking", "fintech",
    "contactless payment", "digital wallet", "cryptocurrency banking",
    "sustainable banking", "green finance", "ESG investing"
]

RSS_FEEDS = {
    "financial_times": "https://www.ft.com/rss/home",
    "reuters_banking": "https://feeds.reuters.com/reuters/businessNews",
    "fintech_news": "https://www.fintechnews.org/feed/",
    "banking_journal": "https://bankingjournal.aba.com/feed/"
}

# Enhanced workflow state with multi-agent tracking
workflow_state = {
    "selected_keywords": [],
    "selected_articles": [],
    "sub_intents": {},
    "competitor_analysis": {},
    "agent_iterations": {},
    "optimization_streams": {},
    "analysis_results": {},
    "serp_data_enhanced": []
}

# Exception classes
class APIError(Exception): pass
class SERPAPIError(APIError): pass
class RSSFeedError(APIError): pass
class AzureAIError(APIError): pass
class AgentError(APIError): pass

async def call_azure_ai(prompt: str, max_tokens: int = 2500, temperature: float = 0.3) -> Dict[str, Any]:
    """Enhanced Azure AI call with temperature control for agent variations"""
    try:
        logger.info(f"Calling Azure AI (temp={temperature}, tokens={max_tokens})...")
        
        response = await asyncio.to_thread(
            azure_client.complete,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
            temperature=temperature
        )
        
        if not response.choices or len(response.choices) == 0:
            raise AzureAIError("No response choices from Azure AI")
        
        content = response.choices[0].message.content
        logger.info(f"Azure AI response: {len(content)} characters")
        
        # Log the raw AI response content before parsing
        logger.info(f"Raw AI response content:\n{content}")
        
        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            # Handle non-JSON responses gracefully
            logger.warning("Non-JSON response from Azure AI: Attempting to fix and re-parse...")
            
            # Simple fix attempt: find first { and last }
            start = content.find('{')
            end = content.rfind('}')
            
            if start != -1 and end != -1:
                try:
                    fixed_content = content[start:end+1]
                    logger.info("Successfully extracted a potential JSON object. Trying to parse...")
                    return json.loads(fixed_content)
                except json.JSONDecodeError:
                    logger.error("Failed to parse fixed JSON content. Original content was likely malformed.")
            
            logger.error(f"Azure AI call failed due to non-parseable JSON content. Original error: {str(e)}")
            return {"response": content, "parse_error": str(e)}
            
    except Exception as e:
        logger.error(f"Azure AI call failed: {e}")
        raise AzureAIError(f"Azure AI error: {str(e)}")

async def fetch_serp_data_enhanced(keyword: str) -> Dict:
    """Enhanced SERP data fetch with comprehensive data extraction"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                "https://serpapi.com/search.json",
                params={
                    "engine": "google",
                    "q": keyword,
                    "api_key": SERPAPI_KEY,
                    "num": 50,
                    "gl": "us",
                    "hl": "en"
                }
            )
            response.raise_for_status()
            data = response.json()
            
            if "error" in data:
                raise SERPAPIError(f"SERP API Error: {data['error']}")
            
            # Log the raw SERP data for debugging
            logger.info(f"Raw SERP data for '{keyword}':\n{json.dumps(data, indent=2)}")
            
            # Enhanced data extraction with competitor analysis
            enhanced_data = {
                "keyword": keyword,
                "organic_results": data.get("organic_results", []),
                "ai_overview": data.get("ai_overview", {}),
                "related_questions": data.get("related_questions", []),
                "people_also_ask": data.get("related_questions", []),
                "search_metadata": data.get("search_metadata", {}),
                "answer_box": data.get("answer_box", {}),
                "knowledge_graph": data.get("knowledge_graph", {}),
                "timestamp": datetime.now().isoformat()
            }
            
            # Save SERP data for analysis
            serp_file = DATA_DIR / "serp_analysis" / f"{keyword.replace(' ', '_')}.json"
            with open(serp_file, 'w') as f:
                json.dump(enhanced_data, f, indent=2)
            
            return enhanced_data
            
    except Exception as e:
        raise SERPAPIError(f"Enhanced SERP error: {str(e)}")

async def extract_sub_intents(keywords: List[str], serp_data: List[Dict]) -> Dict:
    """Extract detailed sub-intents using multi-agent approach"""
    
    # Compile comprehensive data for analysis
    all_paa_questions = []
    ai_overview_content = []
    organic_titles = []
    
    for serp in serp_data:
        all_paa_questions.extend(serp.get("people_also_ask", []))
        if serp.get("ai_overview"):
            ai_overview_content.append(serp["ai_overview"])
        
        # Extract organic result titles for intent mining
        for organic in serp.get("organic_results", [])[:10]:
            organic_titles.append(organic.get("title", ""))
    
    # Load prompt from file
    prompt_template = load_prompt("sub_intents_prompt.txt")

    prompt = prompt_template.format(
        keywords=json.dumps(keywords),
        all_paa_questions=json.dumps(all_paa_questions[:25]),
        ai_overview_content=json.dumps(ai_overview_content),
        organic_titles=json.dumps(organic_titles[:15])
    )
    
    result = await call_azure_ai(prompt, 3500, temperature=0.2)
    
    # Save comprehensive sub-intents analysis
    intents_file = DATA_DIR / "keywords" / f"sub_intents_analysis_{datetime.now().strftime('%Y%m%d_%H%M')}.json"
    with open(intents_file, 'w') as f:
        json.dump(result, f, indent=2)
    
    return result

async def analyze_competitor_aio_content(ai_overview_data: List[Dict]) -> Dict:
    """Analyze competitor content patterns in AI Overview"""
    
    competitor_data = []
    aio_snippets = []
    
    # Extract competitor information from AI Overview
    for aio in ai_overview_data:
        if isinstance(aio, dict):
            # Extract links and snippets from AIO structure
            if "links" in aio:
                for link_data in aio["links"]:
                    if isinstance(link_data, dict):
                        competitor_data.append({
                            "url": link_data.get("link", ""),
                            "title": link_data.get("title", ""),
                            "snippet": link_data.get("snippet", ""),
                            "source": link_data.get("source", "")
                        })
                        
                        if link_data.get("snippet"):
                            aio_snippets.append(link_data["snippet"])
    
    # Load prompt from file
    prompt_template = load_prompt("competitor_aio_prompt.txt")

    prompt = prompt_template.format(
        competitor_data=json.dumps(competitor_data[:10]),
        aio_snippets=json.dumps(aio_snippets[:15])
    )

    result = await call_azure_ai(prompt, 3000, temperature=0.1)
    
    # Save competitor analysis
    comp_file = DATA_DIR / "competitor_content" / f"aio_patterns_{datetime.now().strftime('%Y%m%d_%H%M')}.json"
    with open(comp_file, 'w') as f:
        json.dump(result, f, indent=2)
    
    return result

# =================================
# MULTI-AGENT CONTENT OPTIMIZATION SYSTEM
# =================================

class ContentOptimizationAgent:
    """Base class for content optimization agents with iterative improvement"""
    
    def __init__(self, agent_type: str, optimization_target: str):
        self.agent_type = agent_type
        self.optimization_target = optimization_target
        self.iteration_count = 0
        self.agent_id = f"{agent_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    def select_agent_temperature(self, iteration: int, max_iterations: int) -> float:
        """Select agent temperature based on iteration strategy"""
        # Follow GEO documentation strategy
        if max_iterations == 3:
            return 0.1 if iteration == 1 else 0.7
        else:
            return 0.1 if iteration <= 2 else 0.7
    
    async def analyze_content_gap(self, sub_intent: Dict, competitor_patterns: Dict) -> Dict:
        """Analyze content gaps for specific sub-intent"""
        # Load prompt from file
        prompt_template = load_prompt("content_gap_prompt.txt")
        
        prompt = prompt_template.format(
            sub_intent=json.dumps(sub_intent),
            competitor_patterns=json.dumps(competitor_patterns),
            optimization_target=self.optimization_target
        )
        
        temperature = self.select_agent_temperature(1, 3)
        return await call_azure_ai(prompt, 2500, temperature)
    
    async def generate_optimized_content(self, gap_analysis: Dict, sub_intent: Dict, iteration: int) -> Dict:
        """Generate optimized content with iteration-specific approach"""
        self.iteration_count = iteration
        temperature = self.select_agent_temperature(iteration, 3)
        
        # Determine action: rewrite or write new
        action = "rewrite" if gap_analysis.get("content_gap_analysis", {}).get("missing_content_types") else "write"
        
        # Load prompt from file
        prompt_template = load_prompt("generate_content_prompt.txt")

        prompt = prompt_template.format(
            action=action.upper(),  # <-- ADD .upper() HERE instead of in template
            sub_intent=json.dumps(sub_intent),
            gap_analysis=json.dumps(gap_analysis),
            optimization_target=self.optimization_target,
            iteration=iteration
        )
        
        result = await call_azure_ai(prompt, 3500, temperature)
        
        # Save iteration result with detailed logging
        iteration_file = DATA_DIR / "optimization_iterations" / f"{self.agent_id}_iteration_{iteration}.json"
        with open(iteration_file, 'w') as f:
            json.dump({
                "agent_type": self.agent_type,
                "optimization_target": self.optimization_target,
                "iteration": iteration,
                "temperature": temperature,
                "action": action,
                "sub_intent": sub_intent,
                "result": result,
                "timestamp": datetime.now().isoformat()
            }, f, indent=2)
        
        return result

class AIOOptimizationAgent(ContentOptimizationAgent):
    """Agent specialized for AI Overview optimization"""
    
    def __init__(self):
        super().__init__("aio_agent", "AI Overview")
    
    async def analyze_aio_success_factors(self, current_aio_content: List[Dict]) -> Dict:
        """Analyze what makes content successful in AI Overview"""
        # Load prompt from file
        prompt_template = load_prompt("aio_success_factors_prompt.txt")
        
        prompt = prompt_template.format(current_aio_content=json.dumps(current_aio_content))
        
        return await call_azure_ai(prompt, 2500, temperature=0.1)

class OrganicOptimizationAgent(ContentOptimizationAgent):
    """Agent specialized for organic ranking optimization"""
    
    def __init__(self):
        super().__init__("organic_agent", "Organic Ranking")
    
    async def analyze_ranking_factors(self, serp_organic_results: List[Dict]) -> Dict:
        """Analyze top organic results for ranking patterns"""
        # Load prompt from file
        prompt_template = load_prompt("ranking_factors_prompt.txt")
        
        prompt = prompt_template.format(serp_organic_results=json.dumps(serp_organic_results[:10]))
        
        return await call_azure_ai(prompt, 2500, temperature=0.1)

class PAAOptimizationAgent(ContentOptimizationAgent):
    """Agent specialized for People Also Ask optimization"""
    
    def __init__(self):
        super().__init__("paa_agent", "People Also Ask")
    
    async def analyze_paa_opportunities(self, paa_questions: List[Dict]) -> Dict:
        """Analyze People Also Ask opportunities with question clustering"""
        # Load prompt from file
        prompt_template = load_prompt("paa_opportunities_prompt.txt")
        
        prompt = prompt_template.format(paa_questions=json.dumps(paa_questions))
        
        return await call_azure_ai(prompt, 3000, temperature=0.1)

async def run_multi_agent_iteration(stream_type: str, sub_intent: Dict, iteration_count: int = 3) -> Dict:
    """Run multi-agent iterative content optimization following GEO methodology"""
    
    # Initialize appropriate agent
    if stream_type == "aio_optimization":
        agent = AIOOptimizationAgent()
    elif stream_type == "organic_optimization":
        agent = OrganicOptimizationAgent()
    elif stream_type == "paa_optimization":
        agent = PAAOptimizationAgent()
    else:
        raise AgentError(f"Unknown stream type: {stream_type}")
    
    logger.info(f"🤖 Starting {iteration_count} agent iterations for {stream_type}")
    
    iteration_results = []
    competitor_patterns = workflow_state.get("competitor_analysis", {})
    
    # Multi-agent iteration loop
    for i in range(iteration_count):
        logger.info(f"🔄 Agent iteration {i+1}/{iteration_count}")
        
        try:
            # Step 1: Analyze content gap
            gap_analysis = await agent.analyze_content_gap(sub_intent, competitor_patterns)
            
            # Step 2: Generate optimized content
            content_result = await agent.generate_optimized_content(gap_analysis, sub_intent, i+1)
            
            # Step 3: Evaluate and refine
            evaluation = await evaluate_content_optimization(content_result, stream_type, sub_intent)
            
            iteration_result = {
                "iteration": i + 1,
                "agent_id": agent.agent_id,
                "gap_analysis": gap_analysis,
                "content_result": content_result,
                "evaluation": evaluation,
                "improvement_score": evaluation.get("improvement_score", 0),
                "action_taken": content_result.get("agent_analysis", {}).get("action_taken", "write"),
                "timestamp": datetime.now().isoformat()
            }
            
            iteration_results.append(iteration_result)
            
            # Save iteration status (following GEO documentation)
            await save_iteration_status(agent.agent_id, iteration_result, sub_intent)
            
            # Early stopping if high quality achieved
            if evaluation.get("improvement_score", 0) > 90:
                logger.info(f"✅ High quality achieved at iteration {i+1}, stopping early")
                break
                
        except Exception as e:
            logger.error(f"❌ Iteration {i+1} failed: {e}")
            # Continue with next iteration
            continue
    
    # Select best iteration result
    if iteration_results:
        best_iteration = max(iteration_results, key=lambda x: x["improvement_score"])
    else:
        raise AgentError("All iterations failed")
    
    final_result = {
        "stream_type": stream_type,
        "sub_intent": sub_intent,
        "agent_type": agent.agent_type,
        "total_iterations": len(iteration_results),
        "best_iteration": best_iteration,
        "all_iterations": iteration_results,
        "final_score": best_iteration["improvement_score"],
        "completion_timestamp": datetime.now().isoformat()
    }
    
    # Save final optimization results
    final_file = DATA_DIR / "optimization_iterations" / f"{agent.agent_id}_final_result.json"
    with open(final_file, 'w') as f:
        json.dump(final_result, f, indent=2)
    
    return final_result

async def save_iteration_status(agent_id: str, iteration_result: Dict, sub_intent: Dict):
    """Save iteration status following GEO documentation format"""
    status_entry = {
        "iteration": iteration_result["iteration"],
        "action": iteration_result["action_taken"],
        "sub_intent": sub_intent.get("sub_intent", ""),
        "agent_id": agent_id,
        "content_snippet": iteration_result["content_result"]["optimized_content"]["structured_data"]["snippet_optimization"][:200],
        "improvement_score": iteration_result["improvement_score"],
        "optimization_metrics": iteration_result["content_result"]["optimization_metrics"],
        "timestamp": datetime.now().isoformat()
    }
    
    status_file = DATA_DIR / "status_files" / f"{agent_id}_status.json"
    
    # Load existing status or create new
    status_data = {"iterations": []}
    if status_file.exists():
        with open(status_file, 'r') as f:
            status_data = json.load(f)
    
    status_data["iterations"].append(status_entry)
    
    # Save updated status
    with open(status_file, 'w') as f:
        json.dump(status_data, f, indent=2)

async def evaluate_content_optimization(content_result: Dict, stream_type: str, sub_intent: Dict) -> Dict:
    """Evaluate content optimization quality following GEO methodology"""
    # Load prompt from file
    prompt_template = load_prompt("evaluate_content_prompt.txt")
    
    prompt = prompt_template.format(
        content_result=json.dumps(content_result),
        sub_intent=json.dumps(sub_intent),
        optimization_target=stream_type
    )

    return await call_azure_ai(prompt, 2000, temperature=0.1)

# =================================
# ENHANCED UI COMPONENTS
# =================================

def create_alert(message: str, alert_type: str = "success") -> Div:
    """Create custom alert with enhanced styling"""
    return Div(message, cls=f"alert-{alert_type}")

def INGHeader():
    """Enhanced header with multi-agent system branding"""
    return Div(
        Container(
            DivFullySpaced(
                DivLAligned(
                    Img(src="/static/logo.png", alt="ING Logo", cls="w-16 h-16 mr-4"),
                    Div(
                        H1("ING SEO Intelligence", cls="text-xl font-bold text-white"),
                        P("Multi-Agent Content Optimization Pipeline", cls="text-sm text-white opacity-90")
                    )
                ),
                DivLAligned(
                    Button("🎯 Extract Sub-Intents",
                           cls="btn btn-primary btn-sm mr-3",
                           id="sub-intent-btn",
                           hx_post="/api/extract-sub-intents",
                           hx_target="#sub-intent-results",
                           hx_indicator="#sub-intent-loading",
                           disabled=False), # Enabled by default now
                    Div(id="sub-intent-loading"),
                    Loading(cls="loading loading-ring loading-sm text-white", htmx_indicator=True)
                )
            ),
            cls="py-6"
        ),
        cls="ing-brand-header mb-8"
    )

def MetricsOverview():
    """Enhanced metrics with agent tracking"""
    metrics = [
        {"title": "Keywords Selected", "value": "0", "icon": "🎯", "id": "metric-keywords"},
        {"title": "Sub-Intents Found", "value": "0", "icon": "🧠", "id": "metric-subintents"},
        {"title": "Active Agents", "value": "0", "icon": "🤖", "id": "metric-agents"},
        {"title": "Pipeline Score", "value": "0", "icon": "⚡", "id": "metric-score"}
    ]
    
    return Grid(
        *[
            Card(
                CardBody(
                    DivFullySpaced(
                        Div(
                            H3(metric["value"], cls="text-xl font-bold", id=metric["id"] + "-value", style="color: #000066;"),
                            P(metric["title"], cls="text-sm", style="color: #000066; opacity: 0.8;")
                        ),
                        Div(metric["icon"], cls="text-3xl opacity-60", style="color: #000066;")
                    )
                ),
                cls="metric-card",
                style="background-color: rgba(128, 128, 128, 0.1); border-color: rgba(128, 128, 128, 0.2);"
            )
            for metric in metrics
        ],
        cols_lg=4,
        cols_md=2,
        gap=6,
        cls="mb-8"
    )

def KeywordSelector():
    """Enhanced keyword selection with banking focus"""
    return Card(
        CardHeader(
            DivLAligned(
                Div("🎯", cls="text-2xl mr-3"),
                Div(
                    H3("Banking Keywords", cls="text-lg font-bold", style="color: #000066;"),
                    P("Select keywords for sub-intent analysis", cls="text-sm", style="color: #000066;")
                )
            )
        ),
        CardBody(
            Div(
                # Hardcoded keyword for now
                P(Strong("Keyword to analyze:")),
                P("best insurance tips and tricks", cls="text-sm mb-4", style="color: #000066;"),
                
                # Commenting out original selection code
                # Label("ING Banking Keywords:", cls="text-sm font-bold mb-2"),
                # Select(
                #     *[Option(kw, value=kw) for kw in BANKING_KEYWORDS],
                #     multiple=True,
                #     id="keyword-select",
                #     cls="select select-bordered w-full h-32",
                #     size="8"
                # ),
                Button(
                    "🔍 Analyze Keywords",
                    cls="btn btn-block mt-4",
                    style=f"background-color: {ING_ORANGE}; color: white; border-color: {ING_ORANGE};",
                    hx_post="/api/analyze-keywords",
                    hx_include="#keyword-select",
                    hx_target="#keyword-results",
                    hx_indicator="#keyword-loading"
                ),
                Div(id="keyword-loading", cls="mt-4"),
                cls="space-y-4"
            )
        ),
        CardFooter(
            Div(id="keyword-results")
        ),
        cls="ing-card"
    )

def NewsSelector():
    """RSS news feed selector with enhanced feedback"""
    return Card(
        CardHeader(
            DivLAligned(
                Div("📰", cls="text-2xl mr-3"),
                Div(
                    H3("Financial News Sources", cls="text-lg font-bold", style="color: #000066;"),
                    P("Select feeds for content context", cls="text-sm", style="color: #000066;")
                )
            )
        ),
        CardBody(
            Div(
                *[
                    Label(
                        Input(type="checkbox", value=feed_key, name="rss-feeds", cls="checkbox mr-2"),
                        feed_key.replace("_", " ").title(),
                        cls="cursor-pointer label justify-start",
                        style="color: #000066 !important;"
                    )
                    for feed_key in RSS_FEEDS.keys()
                ],
                Button(
                    "📊 Load News Context",
                    cls="btn btn-block mt-4",
                    style=f"background-color: {ING_ORANGE}; color: white; border-color: {ING_ORANGE};",
                    hx_post="/api/load-news",
                    hx_include="[name='rss-feeds']:checked",
                    hx_target="#news-results",
                    hx_indicator="#news-loading"
                ),
                Div(id="news-loading", cls="mt-4"),
                cls="space-y-2"
            )
        ),
        CardFooter(
            Div(id="news-results", cls="max-h-64 overflow-y-auto")
        ),
        cls="ing-card"
    )

def SubIntentAnalysisPanel():
    """Enhanced panel for sub-intent visualization"""
    return Card(
        CardHeader(
            DivFullySpaced(
                H3("Sub-Intent Analysis", cls="text-lg font-bold", style="color: #000066;"),
                Span("AI-Powered", cls="badge badge-success")
            )
        ),
        CardBody(
            Div(
                id="sub-intent-results",
                cls="space-y-4",
                children=[
                    DivCentered(
                        Div("🧠", cls="text-4xl opacity-30 mb-2"),
                        P("Complete keyword analysis to extract sub-intents", cls="text-gray-500", style="color: #000066;")
                    )
                ]
            )
        ),
        cls="ing-card mb-6"
    )

def EnhancedSankeyWorkflow():
    """Enhanced Sankey with clickable streams and agent workspace"""
    return Card(
        CardHeader(
            DivFullySpaced(
                DivLAligned(
                    Div("🔄", cls="text-2xl mr-3"),
                    Div(
                        H3("Interactive SEO Pipeline", cls="text-lg font-bold", style="color: #000066;"),
                        P("Click thick streams to activate optimization agents", cls="text-sm", style="color: #000066;")
                    )
                ),
                Button(
                    "🚀 Process Enhanced Workflow",
                    cls="btn btn-lg font-bold",
                    style=f"background-color: {ING_ORANGE}; color: white; border-color: {ING_ORANGE};",
                    id="enhanced-workflow-btn",
                    hx_post="/api/process-enhanced-workflow",
                    hx_target="#workflow-results",
                    hx_indicator="#workflow-loading",
                    disabled=True
                )
            )
        ),
        CardBody(
            Div(
                Div(id="workflow-loading"),
                Div(id="sankey-diagram", cls="sankey-container"),
                Div(
                    H5("💡 Instructions", cls="font-bold text-sm mb-2", style="color: #000066;"),
                    P("1. Thick streams = High optimization probability", cls="text-xs", style="color: #000066;"),
                    P("2. Click streams to launch content agents", cls="text-xs", style="color: #000066;"),
                    P("3. Each click triggers 3 iterations of content optimization", cls="text-xs", style="color: #000066;"),
                    cls="mt-4 p-3 bg-blue-50 rounded text-center"
                ),
                cls="mb-4"
            )
        ),
        CardFooter(
            Div(id="workflow-results")
        ),
        cls="ing-card"
    )

def AgentWorkspace():
    """Enhanced workspace for multi-agent content optimization"""
    return Card(
        CardHeader(
            DivFullySpaced(
                H3("Content Optimization Agents", cls="text-lg font-bold", style="color: #000066;"),
                Div(
                    Span("Ready for stream selection", cls="text-sm", style="color: #000066;", id="agent-status"),
                    Span("Standby", cls="badge badge-ghost badge-sm ml-2", id="agent-badge")
                )
            )
        ),
        CardBody(
            Div(
                id="agent-workspace",
                cls="min-h-96",
                children=[
                    DivCentered(
                        Div("🤖", cls="text-6xl opacity-30 mb-4"),
                        H4("Multi-Agent System Ready", cls="text-lg", style="color: #000066;"),
                        P("Click Sankey diagram streams to activate specialized content agents", cls="text-gray-500", style="color: #000066;"),
                        Div(
                            H5("Available Agents:", cls="font-bold text-sm mt-4 mb-2", style="color: #000066;"),
                            Div(
                                Span("🎯 AIO Agent", cls="badge badge-success badge-sm mr-2"),
                                Span("📈 Organic Agent", cls="badge badge-info badge-sm mr-2"),
                                Span("❓ PAA Agent", cls="badge badge-secondary badge-sm")
                            )
                        )
                    )
                ]
            )
        ),
        cls="ing-card"
    )

# =================================
# ENHANCED ROUTES
# =================================

@rt("/")
def enhanced_dashboard():
    """Enhanced dashboard with complete multi-agent system"""
    return Title("ING SEO Intelligence - Multi-Agent System"), Div(
        INGHeader(),
        Container(
            MetricsOverview(),
            Grid(
                KeywordSelector(),
                NewsSelector(),
                gap=6,
                cols_lg=2,
                cls="mb-8"
            ),
            SubIntentAnalysisPanel(),
            EnhancedSankeyWorkflow(),
            AgentWorkspace(),
            cls="max-w-7xl mx-auto"
        ),
        # Enhanced JavaScript for complete workflow management
        Script("""
            window.workflowState = {
                keywordsAnalyzed: false,
                newsLoaded: false,
                subIntentsExtracted: false,
                agentsActive: 0
            };
            
            function checkWorkflowReady() {
                try {
                    const enhancedBtn = document.getElementById('enhanced-workflow-btn');
                    const subIntentBtn = document.getElementById('sub-intent-btn');
                    
                    const basicReady = window.workflowState.keywordsAnalyzed && window.workflowState.newsLoaded;
                    const enhancedReady = basicReady && window.workflowState.subIntentsExtracted;
                    
                    if (enhancedBtn) {
                        enhancedBtn.disabled = !enhancedReady;
                        if (enhancedReady) {
                            enhancedBtn.textContent = '🚀 Ready for Stream Selection';
                            enhancedBtn.classList.add('btn-success');
                        }
                    }
                    
                    if (subIntentBtn) {
                        subIntentBtn.disabled = !basicReady;
                        if (basicReady) {
                            subIntentBtn.classList.remove('btn-disabled');
                            subIntentBtn.classList.add('btn-info');
                        }
                    }
                    
                    updateAgentStatus(enhancedReady);
                    
                } catch (error) {
                    console.error('Error in workflow check:', error);
                }
            }
            
            function updateAgentStatus(ready) {
                const statusEl = document.getElementById('agent-status');
                const badgeEl = document.getElementById('agent-badge');
                
                if (ready) {
                    if (statusEl) statusEl.textContent = 'Ready for optimization';
                    if (badgeEl) {
                        badgeEl.textContent = 'Ready';
                        badgeEl.className = 'badge-success badge-sm ml-2';
                    }
                } else {
                    if (statusEl) statusEl.textContent = 'Waiting for workflow completion';
                    if (badgeEl) {
                        badgeEl.textContent = 'Standby';
                        badgeEl.className = 'badge-ghost badge-sm ml-2';
                    }
                }
            }
            
            function markKeywordsAnalyzed() {
                window.workflowState.keywordsAnalyzed = true;
                console.log('✅ Keywords analyzed');
                checkWorkflowReady();
            }
            
            function markNewsLoaded() {
                window.workflowState.newsLoaded = true;
                console.log('✅ News loaded');
                checkWorkflowReady();
            }
            
            function markSubIntentsExtracted() {
                window.workflowState.subIntentsExtracted = true;
                console.log('✅ Sub-intents extracted');
                checkWorkflowReady();
            }
            
            function updateMetric(id, value) {
                const element = document.getElementById(id + '-value');
                if (element) element.textContent = value;
            }
            
            function incrementActiveAgents() {
                window.workflowState.agentsActive++;
                updateMetric('metric-agents', window.workflowState.agentsActive);
            }
            
            function decrementActiveAgents() {
                window.workflowState.agentsActive = Math.max(0, window.workflowState.agentsActive - 1);
                updateMetric('metric-agents', window.workflowState.agentsActive);
            }
            
            document.addEventListener('DOMContentLoaded', function() {
                window.createEnhancedSankey({nodes: [], links: []}, '#sankey-diagram');
                setInterval(checkWorkflowReady, 2000);
            });
        """)
    )

@rt("/api/analyze-keywords", methods=["POST"])
async def analyze_keywords(request):
    """Enhanced keyword analysis with SERP data collection"""
    try:
        # --- Start Hardcoded Keyword Section ---
        # Commenting out dynamic selection to force a single keyword
        # form = await request.form()
        # keywords = form.getlist("keyword-select")
        # if not keywords:
        #     raise ValueError("No keywords selected")

        keywords = ["best insurance tips and tricks"]
        # --- End Hardcoded Keyword Section ---
        
        workflow_state["selected_keywords"] = keywords
        
        # Fetch enhanced SERP data for each keyword
        serp_results = []
        for keyword in keywords[:8]:  # Limit to 8 keywords for performance
            try:
                serp_data = await fetch_serp_data_enhanced(keyword)
                serp_results.append({
                    "keyword": keyword,
                    "organic_count": len(serp_data.get("organic_results", [])),
                    "has_ai_overview": bool(serp_data.get("ai_overview")),
                    "paa_count": len(serp_data.get("related_questions", [])),
                    "answer_box": bool(serp_data.get("answer_box")),
                    "knowledge_graph": bool(serp_data.get("knowledge_graph"))
                })
            except SERPAPIError as e:
                logger.error(f"SERP error for {keyword}: {e}")
        
        # Store enhanced SERP data
        workflow_state["serp_data_enhanced"] = serp_results
        
        return Div(
            create_alert(f"✅ Analyzed {len(keywords)} keywords with enhanced SERP data", "success"),
            *[
                Div(
                    Strong(result["keyword"]),
                    Div(
                        Span(f"Organic: {result['organic_count']}", cls="badge badge-info badge-sm mr-1"),
                        Span("AI Overview" if result['has_ai_overview'] else "No AIO",
                             cls=f"badge badge-{'success' if result['has_ai_overview'] else 'ghost'} badge-sm mr-1"),
                        Span(f"PAA: {result['paa_count']}", cls="badge badge-secondary badge-sm mr-1"),
                        Span("Answer Box" if result['answer_box'] else "",
                             cls="badge badge-warning badge-sm mr-1" if result['answer_box'] else "hidden"),
                        Span("Knowledge Graph" if result['knowledge_graph'] else "",
                             cls="badge badge-accent badge-sm" if result['knowledge_graph'] else "hidden")
                    ),
                    cls="p-3 rounded mb-2",
                    style="background-color: rgba(128, 128, 128, 0.05); border: 1px solid rgba(128, 128, 128, 0.1);"
                )
                for result in serp_results
            ],
            Script(f"""
                updateMetric('metric-keywords', '{len(keywords)}');
                markKeywordsAnalyzed();
                console.log('✅ Enhanced keyword analysis complete with SERP data');
            """)
        )
        
    except Exception as e:
        logger.error(f"Enhanced keyword analysis error: {e}")
        return create_alert(f"❌ Error: {str(e)}", "error")

@rt("/api/load-news", methods=["POST"])
async def load_news(request):
    """Enhanced news loading with article context"""
    try:
        form = await request.form()
        selected_feeds = form.getlist("rss-feeds")
        
        if not selected_feeds:
            return create_alert("No feeds selected", "warning")
        
        feeds_data = await fetch_rss_feeds(selected_feeds)
        workflow_state["feeds_data"] = feeds_data
        
        article_count = sum(len(feed_info["entries"]) for feed_info in feeds_data.values())
        
        articles_html = []
        for feed_name, feed_info in feeds_data.items():
            articles_html.append(
                Div(
                    H5(feed_info["title"], cls="text-sm font-bold mb-2"),
                    *[
                        Div(
                            H6(article["title"], cls="text-sm font-medium mb-1"),
                            P(article["summary"][:150] + "...", cls="text-xs mb-2", style="color: rgba(128, 128, 128, 0.8);"),
                            DivFullySpaced(
                                A("Read Full", href=article["link"], target="_blank",
                                  cls="text-xs text-blue-600 hover:underline"),
                                Button(
                                    "Select for Context",
                                    cls="btn btn-xs btn-primary",
                                    hx_post="/api/select-article",
                                    hx_vals=json.dumps({
                                        "title": article["title"],
                                        "summary": article["summary"],
                                        "link": article["link"]
                                    }),
                                    hx_target="#selected-articles",
                                    hx_swap="beforeend"
                                )
                            ),
                            cls="p-2 rounded mb-2 transition-colors",
                            style="background-color: rgba(128, 128, 128, 0.05); border: 1px solid rgba(128, 128, 128, 0.1);"
                        )
                        for article in feed_info["entries"][:4]
                    ],
                    cls="mb-4"
                )
            )
        
        articles_html.append(
            Div(
                H5("Selected Context Articles", cls="text-sm font-bold mb-2"),
                Div(id="selected-articles", cls="space-y-1"),
                cls="mt-4 p-3 bg-green-50 rounded"
            )
        )
        
        return Div(
            create_alert(f"✅ Loaded {article_count} articles from {len(selected_feeds)} feeds", "success"),
            *articles_html,
            Script(f"""
                updateMetric('metric-articles', '{article_count}');
                markNewsLoaded();
                console.log('✅ News context loaded for sub-intent analysis');
            """)
        )
        
    except Exception as e:
        logger.error(f"Enhanced news loading error: {e}")
        return create_alert(f"❌ News loading failed: {str(e)}", "error")

async def fetch_rss_feeds(selected_feeds: List[str]) -> Dict:
    """Enhanced RSS feed fetching with better error handling"""
    feeds_data = {}
    
    for feed_name in selected_feeds:
        if feed_name not in RSS_FEEDS:
            continue
            
        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                response = await client.get(RSS_FEEDS[feed_name])
                response.raise_for_status()
                
                feed = feedparser.parse(response.text)
                if feed.entries:
                    feeds_data[feed_name] = {
                        "title": feed.feed.get("title", feed_name),
                        "entries": [
                            {
                                "title": entry.title,
                                "link": entry.link,
                                "summary": entry.get("summary", "")[:400],
                                "published": entry.get("published", ""),
                                "tags": [tag.term for tag in entry.get("tags", [])][:3]
                            }
                            for entry in feed.entries[:10]
                        ]
                    }
                    logger.info(f"✅ Loaded {len(feed.entries)} articles from {feed_name}")
        except Exception as e:
            logger.error(f"Error fetching {feed_name}: {e}")
    
    return feeds_data

@rt("/api/select-article", methods=["POST"])
async def select_article(request):
    """Enhanced article selection with context tracking"""
    try:
        form = await request.form()
        article_data = json.loads(form.get("hx-vals", "{}"))
        
        if "selected_articles" not in workflow_state:
            workflow_state["selected_articles"] = []
        workflow_state["selected_articles"].append(article_data)
        
        return Div(
            DivFullySpaced(
                Span(article_data["title"][:40] + "...", cls="text-xs font-medium"),
                Button("×", cls="btn btn-xs btn-ghost ml-1",
                       onclick="this.parentElement.parentElement.remove()")
            ),
            cls="bg-white border border-gray-200 rounded p-2 mb-1"
        )
        
    except Exception as e:
        return Span(f"Error: {str(e)}", cls="text-error text-xs")

@rt("/api/extract-sub-intents", methods=["POST"])
async def extract_sub_intents_route():
    """Extract sub-intents with competitor analysis"""
    try:
        if not workflow_state.get("selected_keywords"):
            raise ValueError("No keywords selected for sub-intent analysis")
        
        logger.info("🧠 Starting sub-intent extraction...")
        
        # Get enhanced SERP data
        serp_data_list = []
        for keyword in workflow_state["selected_keywords"]:
            try:
                serp_data = await fetch_serp_data_enhanced(keyword)
                serp_data_list.append(serp_data)
            except Exception as e:
                logger.error(f"Error fetching enhanced SERP for {keyword}: {e}")
        
        # Extract sub-intents using LLM
        sub_intents_result = await extract_sub_intents(
            workflow_state["selected_keywords"],
            serp_data_list
        )
        
        workflow_state["sub_intents"] = sub_intents_result
        workflow_state["serp_data_enhanced"] = serp_data_list
        
        # Analyze competitor AIO content
        ai_overview_data = [serp.get("ai_overview", {}) for serp in serp_data_list if serp.get("ai_overview")]
        
        if ai_overview_data:
            competitor_analysis = await analyze_competitor_aio_content(ai_overview_data)
            workflow_state["competitor_analysis"] = competitor_analysis
            logger.info("✅ Competitor AIO analysis complete")
        
        # Display enhanced sub-intents with probability visualization
        sub_intents_html = []
        total_sub_intents = 0
        
        for keyword_intent in sub_intents_result.get("sub_intents", []):
            keyword = keyword_intent.get("keyword", "Unknown")
            intents = keyword_intent.get("intents", [])
            total_sub_intents += len(intents)
            
            sub_intents_html.append(
                Div(
                    H4(keyword, cls="font-bold text-lg mb-3 text-primary"),
                    *[
                        Div(
                            DivFullySpaced(
                                Div(
                                    H5(intent["sub_intent"], cls="font-semibold text-sm"),
                                    P(intent["user_motivation"], cls="text-xs mb-1", style="color: rgba(128, 128, 128, 0.8);"),
                                    P(f"Context: {intent['search_context']}", cls="text-xs", style="color: rgba(128, 128, 128, 0.7);")
                                ),
                                Div(
                                    Div(
                                        Span(f"AIO: {intent['aio_probability']}%",
                                             cls=f"badge badge-sm mr-1 " + get_probability_class(intent['aio_probability'])),
                                        Span(f"Organic: {intent['organic_probability']}%",
                                             cls=f"badge badge-sm mr-1 " + get_probability_class(intent['organic_probability'])),
                                        Span(f"PAA: {intent['paa_probability']}%",
                                             cls=f"badge badge-sm " + get_probability_class(intent['paa_probability']))
                                    ),
                                    P(f"{intent['intent_type']} | {intent['competition_level']} competition",
                                      cls="text-xs font-medium mt-1", style="color: rgba(128, 128, 128, 0.7);"),
                                    P(f"Gap Score: {intent['content_gap_score']}%",
                                      cls="text-xs text-orange-600 font-medium")
                                )
                            ),
                            cls="sub-intent-card p-3 mb-2"
                        )
                        for intent in intents[:6]  # Show top 6 sub-intents
                    ],
                    cls="mb-6"
                )
            )
        
        # Add intent clusters visualization
        clusters_html = []
        for cluster in sub_intents_result.get("intent_clusters", []):
            clusters_html.append(
                Div(
                    H5(f"📋 {cluster['cluster_name']}", cls="font-bold text-sm mb-2"),
                    P(cluster["content_strategy"], cls="text-xs mb-2", style="color: rgba(128, 128, 128, 0.8);"),
                    Div(
                        *[Span(intent, cls="badge badge-outline badge-xs mr-1")
                          for intent in cluster["sub_intents"][:4]],
                        Span(f"Priority: {cluster['optimization_priority']}",
                             cls=f"badge badge-sm " +
                             ("badge-error" if cluster['optimization_priority'] == "high" else
                              "badge-warning" if cluster['optimization_priority'] == "medium" else "badge-ghost"))
                    ),
                    cls="p-3 bg-blue-50 rounded mb-3"
                )
            )
        
        return Div(
            create_alert("✅ Sub-Intent Analysis Complete! Ready for enhanced workflow.", "success"),
            
            # Sub-intents by keyword
            Div(
                H4("Sub-Intents by Keyword", cls="text-lg font-bold mb-4"),
                *sub_intents_html,
                cls="mb-6"
            ),
            
            # Intent clusters
            Div(
                H4("Intent Clusters", cls="text-lg font-bold mb-4"),
                *clusters_html,
                cls="mb-6"
            ),
            
            # Optimization recommendations
            Div(
                H4("Optimization Recommendations", cls="text-lg font-bold mb-4"),
                Div(
                    *[
                        Div(
                            H6(rec_type.replace("_", " ").title(), cls="font-bold text-sm"),
                            Ul(*[Li(rec, cls="text-xs") for rec in recommendations[:3]]),
                            cls="p-3 bg-yellow-50 rounded mb-2"
                        )
                        for rec_type, recommendations in sub_intents_result.get("optimization_recommendations", {}).items()
                    ]
                ),
                cls="mb-6"
            ),
            
            Script(f"""
                updateMetric('metric-subintents', '{total_sub_intents}');
                markSubIntentsExtracted();
                console.log('✅ Sub-intent extraction complete with {total_sub_intents} intents');
            """)
        )
        
    except Exception as e:
        logger.error(f"Sub-intent extraction error: {e}")
        return create_alert(f"❌ Sub-Intent Error: {str(e)}", "error")

def get_probability_class(probability: int) -> str:
    """Get CSS class based on probability score"""
    if probability >= 70:
        return "badge-success"
    elif probability >= 40:
        return "badge-warning"
    else:
        return "badge-error"

@rt("/api/process-enhanced-workflow", methods=["POST"])
async def process_enhanced_workflow():
    """Process enhanced workflow with interactive Sankey streams"""
    try:
        if not workflow_state.get("sub_intents"):
            raise ValueError("No sub-intents available. Run sub-intent analysis first.")
        
        logger.info("🚀 Starting enhanced workflow processing...")
        
        # Initialize optimization streams tracking
        workflow_state["optimization_streams"] = {}
        
        # Generate enhanced Sankey data with clickable streams
        sankey_data = generate_enhanced_sankey_data()
        
        # Calculate enhanced metrics
        total_sub_intents = count_total_sub_intents()
        high_prob_streams = count_high_probability_streams()
        competitor_pages = len(workflow_state.get("competitor_analysis", {}))
        
        return Div(
            create_alert("✅ Enhanced Workflow Ready! Click thick streams to launch content agents.", "success"),
            
            # Enhanced workflow summary
            Div(
                H4("🎯 Enhanced Analysis Complete", cls="text-lg font-bold mb-4"),
                
                Grid(
                    Div(
                        H5("Sub-Intents Identified", cls="font-bold"),
                        P(f"{total_sub_intents}", cls="text-2xl font-bold text-primary")
                    ),
                    Div(
                        H5("High-Probability Streams", cls="font-bold"),
                        P(f"{high_prob_streams}", cls="text-2xl font-bold text-secondary")
                    ),
                    Div(
                        H5("Competitor Insights", cls="font-bold"),
                        P(f"{competitor_pages}", cls="text-2xl font-bold text-accent")
                    ),
                    cols_lg=3,
                    gap=4
                ),
                
                # Stream selection guide
                Div(
                    H5("🎯 Multi-Agent Optimization Guide", cls="font-bold mb-3"),
                    Grid(
                        Div(
                            H6("🎯 AI Overview Stream", cls="font-bold text-green-600"),
                            P("Click thick green streams to launch AIO optimization agents", cls="text-xs"),
                            P("Best for: Informational content, direct answers", cls="text-xs", style="color: rgba(128, 128, 128, 0.7);")
                        ),
                        Div(
                            H6("📈 Organic Ranking Stream", cls="font-bold text-blue-600"),
                            P("Click thick blue streams for SEO ranking optimization", cls="text-xs"),
                            P("Best for: Commercial content, detailed guides", cls="text-xs", style="color: rgba(128, 128, 128, 0.7);")
                        ),
                        Div(
                            H6("❓ People Also Ask Stream", cls="font-bold text-purple-600"),
                            P("Click thick purple streams for Q&A optimization", cls="text-xs"),
                            P("Best for: FAQ content, specific questions", cls="text-xs", style="color: rgba(128, 128, 128, 0.7);")
                        ),
                        cols_lg=3,
                        gap=3
                    ),
                    cls="p-4 bg-blue-50 rounded mt-4"
                ),
                
                cls="p-4 bg-base-50 rounded mt-4"
            ),
            
            # Update enhanced Sankey with clickable streams
            Script(f"""
                console.log('🔄 Updating enhanced Sankey with stream selection...');
                const enhancedSankeyData = {json.dumps(sankey_data)};
                console.log('Enhanced Sankey data:', enhancedSankeyData);
                
                if (window.createEnhancedSankey) {{
                    window.createEnhancedSankey(enhancedSankeyData, '#sankey-diagram');
                }} else {{
                    console.error('createEnhancedSankey function not available');
                }}
                
                updateMetric('metric-score', '{calculate_enhanced_pipeline_score()}');
                console.log('✅ Enhanced workflow visualization updated');
            """)
        )
        
    except Exception as e:
        logger.error(f"Enhanced workflow error: {e}")
        return create_alert(f"❌ Enhanced Workflow Error: {str(e)}", "error")

@rt("/api/select-stream", methods=["POST"])
async def select_optimization_stream(request):
    """Handle optimization stream selection and launch multi-agent iteration"""
    try:
        form = await request.form()
        stream_type = form.get("stream_type")
        target_node = form.get("target_node")
        probability_score = float(form.get("probability_score", 0))
        source_node = form.get("source_node")
        
        logger.info(f"🎯 Stream selected: {stream_type} for {target_node} (probability: {probability_score}%)")
        
        if not workflow_state.get("sub_intents"):
            raise ValueError("No sub-intents available. Run sub-intent analysis first.")
        
        # Find best sub-intent for this stream
        relevant_sub_intent = find_best_sub_intent_for_stream(stream_type, target_node)
        
        if not relevant_sub_intent:
            raise ValueError(f"No suitable sub-intent found for {stream_type}")
        
        # Start multi-agent iteration (3 iterations as per GEO methodology)
        logger.info(f"🤖 Launching multi-agent optimization for: {relevant_sub_intent.get('sub_intent', 'Unknown')}")
        
        agent_result = await run_multi_agent_iteration(stream_type, relevant_sub_intent, 3)
        
        # Store results
        if "optimization_streams" not in workflow_state:
            workflow_state["optimization_streams"] = {}
        workflow_state["optimization_streams"][stream_type] = agent_result
        
        # Display comprehensive agent results
        return Div(
            create_alert(f"✅ {target_node} Optimization Complete! 3 agent iterations finished.", "success"),
            
            # Agent optimization summary
            Div(
                H4(f"🤖 {target_node} Agent Results", cls="font-bold text-lg mb-4"),
                
                # Key metrics
                Div(
                    DivFullySpaced(
                        Div(
                            H5("Final Quality Score", cls="font-bold text-sm"),
                            P(f"{agent_result['final_score']}/100", cls="text-2xl font-bold text-primary")
                        ),
                        Div(
                            H5("Agent Iterations", cls="font-bold text-sm"),
                            P(f"{agent_result['total_iterations']}", cls="text-2xl font-bold text-secondary")
                        ),
                        Div(
                            H5("Optimization Target", cls="font-bold text-sm"),
                            P(f"{target_node}", cls="text-sm font-medium text-accent")
                        )
                    ),
                    cls="p-4 bg-green-50 rounded mb-4"
                ),
                
                # Sub-intent being optimized
                Div(
                    H5("🎯 Target Sub-Intent", cls="font-bold mb-2"),
                    P(relevant_sub_intent.get("sub_intent", "Unknown"), cls="font-medium text-sm mb-1"),
                    P(relevant_sub_intent.get("user_motivation", ""), cls="text-xs text-gray-600 mb-2"),
                    Div(
                        Span(f"Probability: {relevant_sub_intent.get(stream_type.replace('_optimization', '_probability'), 0)}%",
                             cls="badge badge-primary badge-sm mr-2"),
                        Span(f"Gap Score: {relevant_sub_intent.get('content_gap_score', 0)}%",
                             cls="badge badge-warning badge-sm")
                    ),
                    cls="p-3 bg-blue-50 rounded mb-4"
                ),
                
                # Agent iteration progress
                Div(
                    H5("🔄 Agent Iteration Progress", cls="font-bold mb-3"),
                    *[
                        Div(
                            DivFullySpaced(
                                Div(
                                    Strong(f"Iteration {iteration['iteration']}"),
                                    P(f"Action: {iteration['action_taken']}", cls="text-xs text-gray-600")
                                ),
                                Div(
                                    Span(f"Score: {iteration['improvement_score']}/100",
                                         cls=f"badge badge-sm " +
                                         ("badge-success" if iteration['improvement_score'] > 80 else
                                          "badge-warning" if iteration['improvement_score'] > 60 else "badge-error")),
                                    P(f"Quality: {iteration['content_result']['optimization_metrics']['content_quality_score']}/100",
                                      cls="text-xs text-gray-500 mt-1")
                                )
                            ),
                            cls=f"agent-iteration p-3 mb-2 " +
                               ("agent-active" if iteration == agent_result['best_iteration'] else "")
                        )
                        for iteration in agent_result["all_iterations"]
                    ],
                    cls="mb-4"
                ),
                
                # Best content result preview
                Details(
                    Summary("📄 View Optimized Content", cls="font-bold cursor-pointer text-primary"),
                    Div(
                        H6("✨ Optimized Title:", cls="font-semibold text-sm mb-1"),
                        Div(
                            agent_result["best_iteration"]["content_result"]["optimized_content"]["title"],
                            cls="content-preview mb-3"
                        ),
                        
                        H6("📝 Content Body Preview:", cls="font-semibold text-sm mb-1"),
                        Div(
                            agent_result["best_iteration"]["content_result"]["optimized_content"]["content_body"][:400] + "...",
                            cls="content-preview mb-3"
                        ),
                        
                        H6("🎯 Key Optimization Snippet:", cls="font-semibold text-sm mb-1"),
                        Div(
                            agent_result["best_iteration"]["content_result"]["optimized_content"]["structured_data"]["snippet_optimization"],
                            cls="content-preview mb-3 bg-green-50 border-green-200"
                        ),
                        
                        # Export options
                        DivFullySpaced(
                            Button(
                                "📄 Export Full Content",
                                cls="btn btn-primary btn-sm",
                                hx_post="/api/export-content",
                                hx_vals=json.dumps({
                                    "stream_type": stream_type,
                                    "agent_id": agent_result["best_iteration"]["agent_id"]
                                }),
                                hx_target="#export-results"
                            ),
                            Button(
                                "📊 View Agent Logs",
                                cls="btn btn-outline btn-sm",
                                hx_post="/api/view-agent-logs",
                                hx_vals=json.dumps({"agent_id": agent_result["best_iteration"]["agent_id"]}),
                                hx_target="#agent-logs"
                            )
                        ),
                        
                        Div(id="export-results", cls="mt-4"),
                        Div(id="agent-logs", cls="mt-4")
                    ),
                    cls="mt-4"
                ),
                
                cls="space-y-4"
            ),
            
            # Update metrics
            Script(f"""
                incrementActiveAgents();
                console.log('✅ Agent optimization complete for {target_node}');
            """)
        )
        
    except Exception as e:
        logger.error(f"Stream selection error: {e}")
        return create_alert(f"❌ Stream Selection Error: {str(e)}", "error")

def find_best_sub_intent_for_stream(stream_type: str, target_node: str) -> Optional[Dict]:
    """Find the best sub-intent for the selected optimization stream"""
    sub_intents_data = workflow_state.get("sub_intents", {})
    
    # Map stream types to probability fields
    stream_score_map = {
        "aio_optimization": "aio_probability",
        "organic_optimization": "organic_probability",
        "paa_optimization": "paa_probability"
    }
    
    score_field = stream_score_map.get(stream_type, "aio_probability")
    
    best_sub_intent = None
    best_score = 0
    
    # Find sub-intent with highest probability for this stream
    for keyword_intent in sub_intents_data.get("sub_intents", []):
        for intent in keyword_intent.get("intents", []):
            score = intent.get(score_field, 0)
            gap_score = intent.get("content_gap_score", 0)
            
            # Combined score: probability + content gap opportunity
            combined_score = (score * 0.7) + (gap_score * 0.3)
            
            if combined_score > best_score:
                best_score = combined_score
                best_sub_intent = intent
                best_sub_intent["combined_optimization_score"] = combined_score
    
    logger.info(f"Selected sub-intent for {stream_type}: {best_sub_intent.get('sub_intent', 'None')} (score: {best_score:.1f})")
    return best_sub_intent

@rt("/api/export-content", methods=["POST"])
async def export_content(request):
    """Export optimized content from agent iterations"""
    try:
        form = await request.form()
        export_data = json.loads(form.get("hx-vals", "{}"))
        stream_type = export_data.get("stream_type")
        agent_id = export_data.get("agent_id")
        
        if not stream_type or stream_type not in workflow_state.get("optimization_streams", {}):
            raise ValueError("No optimization results available for export")
        
        agent_result = workflow_state["optimization_streams"][stream_type]
        best_content = agent_result["best_iteration"]["content_result"]["optimized_content"]
        
        # Create comprehensive export
        export_content_data = {
            "stream_type": stream_type,
            "optimization_target": agent_result["best_iteration"]["content_result"]["optimization_metrics"],
            "content": best_content,
            "export_timestamp": datetime.now().isoformat(),
            "agent_analysis": agent_result["best_iteration"]["content_result"]["agent_analysis"]
        }
        
        # Save export file
        export_file = DATA_DIR / "optimization_iterations" / f"export_{stream_type}_{datetime.now().strftime('%Y%m%d_%H%M')}.json"
        with open(export_file, 'w') as f:
            json.dump(export_content_data, f, indent=2)
        
        return Div(
            H5("📄 Content Export Ready", cls="font-bold mb-3"),
            
            # Exportable content sections
            Div(
                H6("SEO Title:", cls="font-semibold text-sm mb-1"),
                Textarea(
                    best_content["title"],
                    cls="textarea textarea-bordered w-full mb-3",
                    readonly=True,
                    rows="2"
                ),
                
                H6("Meta Description:", cls="font-semibold text-sm mb-1"),
                Textarea(
                    best_content["meta_description"],
                    cls="textarea textarea-bordered w-full mb-3",
                    readonly=True,
                    rows="3"
                ),
                
                H6("Optimized Content Body:", cls="font-semibold text-sm mb-1"),
                Textarea(
                    best_content["content_body"],
                    cls="textarea textarea-bordered w-full mb-3",
                    readonly=True,
                    rows="12"
                ),
                
                H6("Key Optimization Snippet:", cls="font-semibold text-sm mb-1"),
                Textarea(
                    best_content["structured_data"]["snippet_optimization"],
                    cls="textarea textarea-bordered w-full mb-3",
                    readonly=True,
                    rows="4"
                ),
                
                # Export actions
                DivFullySpaced(
                    Button("💾 Download JSON", cls="btn btn-primary btn-sm",
                           onclick=f"downloadContent('{export_file.name}')"),
                    Button("📋 Copy All", cls="btn btn-outline btn-sm",
                           onclick="copyAllContent()")
                )
            ),
            cls="export-content"
        )
        
    except Exception as e:
        logger.error(f"Content export error: {e}")
        return create_alert(f"❌ Export Error: {str(e)}", "error")

@rt("/api/view-agent-logs", methods=["POST"])
async def view_agent_logs(request):
    """View detailed agent iteration logs"""
    try:
        form = await request.form()
        log_data = json.loads(form.get("hx-vals", "{}"))
        agent_id = log_data.get("agent_id")
        
        # Load agent status file
        status_file = DATA_DIR / "status_files" / f"{agent_id}_status.json"
        
        if not status_file.exists():
            return create_alert("No agent logs found", "warning")
        
        with open(status_file, 'r') as f:
            status_data = json.load(f)
        
        # Display agent logs
        logs_html = []
        for iteration in status_data.get("iterations", []):
            logs_html.append(
                Div(
                    H6(f"Iteration {iteration['iteration']}", cls="font-bold text-sm mb-2"),
                    Grid(
                        Div(
                            P("Action:", cls="text-xs font-bold"),
                            P(iteration["action"], cls="text-xs")
                        ),
                        Div(
                            P("Improvement Score:", cls="text-xs font-bold"),
                            P(f"{iteration['improvement_score']}/100", cls="text-xs")
                        ),
                        Div(
                            P("Sub-Intent:", cls="text-xs font-bold"),
                            P(iteration["sub_intent"][:50] + "...", cls="text-xs")
                        ),
                        cols_lg=3,
                        gap=2
                    ),
                    P("Content Snippet:", cls="text-xs font-bold mt-2"),
                    P(iteration["content_snippet"] + "...", cls="text-xs text-gray-600 bg-gray-50 p-2 rounded"),
                    cls="border border-gray-200 rounded p-3 mb-3"
                )
            )
        
        return Div(
            H5("📊 Agent Iteration Logs", cls="font-bold mb-3"),
            *logs_html,
            P(f"Total iterations: {len(status_data.get('iterations', []))}",
              cls="text-sm text-gray-500 mt-4")
        )
        
    except Exception as e:
        logger.error(f"Agent logs error: {e}")
        return create_alert(f"❌ Logs Error: {str(e)}", "error")

def generate_enhanced_sankey_data() -> Dict:
    """Generate enhanced Sankey data with sub-intents and stream probabilities"""
    try:
        sub_intents_data = workflow_state.get("sub_intents", {})
        
        # Calculate stream probabilities from sub-intents
        all_intents = []
        for keyword_intent in sub_intents_data.get("sub_intents", []):
            all_intents.extend(keyword_intent.get("intents", []))
        
        if not all_intents:
            return create_default_enhanced_sankey()
        
        # Calculate weighted averages based on content gap scores
        aio_scores = [(intent.get("aio_probability", 0) * intent.get("content_gap_score", 50) / 100) for intent in all_intents]
        organic_scores = [(intent.get("organic_probability", 0) * intent.get("content_gap_score", 50) / 100) for intent in all_intents]
        paa_scores = [(intent.get("paa_probability", 0) * intent.get("content_gap_score", 50) / 100) for intent in all_intents]
        
        avg_aio = sum(aio_scores) / len(aio_scores) if aio_scores else 30
        avg_organic = sum(organic_scores) / len(organic_scores) if organic_scores else 60
        avg_paa = sum(paa_scores) / len(paa_scores) if paa_scores else 25
        
        keyword_count = len(workflow_state.get("selected_keywords", []))
        sub_intent_count = len(all_intents)
        
        # Enhanced node values representing optimization potential
        content_analysis_value = (avg_aio + avg_organic + avg_paa) / 3
        
        return {
            "nodes": [
                {"id": "Keywords", "value": keyword_count * 20},
                {"id": "Sub-Intents", "value": sub_intent_count * 12},
                {"id": "Content Analysis", "value": content_analysis_value},
                {"id": "AI Overview", "value": avg_aio},
                {"id": "Organic Ranking", "value": avg_organic},
                {"id": "People Also Ask", "value": avg_paa}
            ],
            "links": [
                {"source": "Keywords", "target": "Sub-Intents", "value": max(10, sub_intent_count / 1.5)},
                {"source": "Sub-Intents", "target": "Content Analysis", "value": max(8, content_analysis_value / 8)},
                {"source": "Content Analysis", "target": "AI Overview", "value": max(3, avg_aio / 12)},
                {"source": "Content Analysis", "target": "Organic Ranking", "value": max(6, avg_organic / 8)},
                {"source": "Content Analysis", "target": "People Also Ask", "value": max(2, avg_paa / 15)}
            ]
        }
        
    except Exception as e:
        logger.error(f"Error generating enhanced Sankey data: {e}")
        return create_default_enhanced_sankey()

def create_default_enhanced_sankey() -> Dict:
    """Create default enhanced Sankey structure"""
    return {
        "nodes": [
            {"id": "Keywords", "value": 80},
            {"id": "Sub-Intents", "value": 60},
            {"id": "Content Analysis", "value": 70},
            {"id": "AI Overview", "value": 35},
            {"id": "Organic Ranking", "value": 85},
            {"id": "People Also Ask", "value": 30}
        ],
        "links": [
            {"source": "Keywords", "target": "Sub-Intents", "value": 12},
            {"source": "Sub-Intents", "target": "Content Analysis", "value": 9},
            {"source": "Content Analysis", "target": "AI Overview", "value": 4},
            {"source": "Content Analysis", "target": "Organic Ranking", "value": 10},
            {"source": "Content Analysis", "target": "People Also Ask", "value": 3}
        ]
    }

def count_total_sub_intents() -> int:
    """Count total sub-intents identified across all keywords"""
    sub_intents_data = workflow_state.get("sub_intents", {})
    total = 0
    for keyword_intent in sub_intents_data.get("sub_intents", []):
        total += len(keyword_intent.get("intents", []))
    return total

def count_high_probability_streams() -> int:
    """Count streams with high probability (>70) for any optimization target"""
    sub_intents_data = workflow_state.get("sub_intents", {})
    high_prob_count = 0
    
    for keyword_intent in sub_intents_data.get("sub_intents", []):
        for intent in keyword_intent.get("intents", []):
            if (intent.get("aio_probability", 0) > 70 or
                intent.get("organic_probability", 0) > 70 or
                intent.get("paa_probability", 0) > 70):
                high_prob_count += 1
    
    return high_prob_count

def calculate_enhanced_pipeline_score() -> int:
    """Calculate enhanced pipeline score based on sub-intents and optimization potential"""
    try:
        sub_intents_data = workflow_state.get("sub_intents", {})
        
        if not sub_intents_data.get("sub_intents"):
            return 0
        
        all_intents = []
        for keyword_intent in sub_intents_data.get("sub_intents", []):
            all_intents.extend(keyword_intent.get("intents", []))
        
        if not all_intents:
            return 0
        
        # Calculate weighted score based on optimization potential
        total_score = 0
        total_weight = 0
        
        for intent in all_intents:
            # Weight by content gap score (higher gap = more opportunity)
            gap_weight = intent.get("content_gap_score", 50) / 100
            
            # Average of all probability streams
            avg_probability = (
                intent.get("aio_probability", 0) +
                intent.get("organic_probability", 0) +
                intent.get("paa_probability", 0)
            ) / 3
            
            total_score += avg_probability * gap_weight
            total_weight += gap_weight
        
        pipeline_score = int(total_score / total_weight) if total_weight > 0 else 0
        return max(0, min(100, pipeline_score))
        
    except Exception as e:
        logger.error(f"Error calculating enhanced pipeline score: {e}")
        return 0

# =================================
# TESTING AND UTILITY ROUTES
# =================================

@rt("/api/test-azure")
async def test_azure():
    """Test Azure AI connectivity with enhanced feedback"""
    try:
        result = await call_azure_ai(
            'Return only this JSON: {"test": "success", "deployment": "gpt-4o", "timestamp": "' +
            datetime.now().isoformat() + '"}',
            100
        )
        return create_alert(f"✅ Azure AI Connected: {json.dumps(result)}", "success")
    except Exception as e:
        return create_alert(f"❌ Azure AI Error: {str(e)}", "error")

@rt("/api/reset-workflow", methods=["POST"])
async def reset_workflow():
    """Reset workflow state for fresh analysis"""
    try:
        # Clear workflow state
        workflow_state.clear()
        workflow_state.update({
            "selected_keywords": [],
            "selected_articles": [],
            "sub_intents": {},
            "competitor_analysis": {},
            "agent_iterations": {},
            "optimization_streams": {},
            "analysis_results": {},
            "serp_data_enhanced": []
        })
        
        return Div(
            create_alert("✅ Workflow reset complete. Ready for new analysis.", "success"),
            Script("""
                // Reset UI state
                window.workflowState = {
                    keywordsAnalyzed: false,
                    newsLoaded: false,
                    subIntentsExtracted: false,
                    agentsActive: 0
                };
                
                // Reset metrics
                updateMetric('metric-keywords', '0');
                updateMetric('metric-subintents', '0');
                updateMetric('metric-agents', '0');
                updateMetric('metric-score', '0');
                
                // Reset Sankey
                window.createEnhancedSankey({nodes: [], links: []}, '#sankey-diagram');
                
                console.log('✅ Workflow state reset');
            """)
        )
        
    except Exception as e:
        return create_alert(f"❌ Reset Error: {str(e)}", "error")

@rt("/api/workflow-status")
async def get_workflow_status():
    """Get current workflow status for debugging"""
    try:
        status = {
            "keywords_count": len(workflow_state.get("selected_keywords", [])),
            "sub_intents_count": count_total_sub_intents(),
            "active_streams": len(workflow_state.get("optimization_streams", {})),
            "competitor_analysis": bool(workflow_state.get("competitor_analysis")),
            "serp_data_available": bool(workflow_state.get("serp_data_enhanced")),
            "feeds_loaded": bool(workflow_state.get("feeds_data")),
            "pipeline_score": calculate_enhanced_pipeline_score()
        }
        
        return Div(
            H5("🔍 Workflow Status", cls="font-bold mb-3"),
            *[
                P(f"{key.replace('_', ' ').title()}: {value}", cls="text-sm mb-1")
                for key, value in status.items()
            ],
            cls="p-4 bg-gray-50 rounded"
        )
        
    except Exception as e:
        return create_alert(f"❌ Status Error: {str(e)}", "error")

# =================================
# ADDITIONAL UTILITY FUNCTIONS
# =================================

def extract_text_content(html_content: str) -> str:
    """Enhanced text extraction from HTML content"""
    # Remove script and style elements
    html_content = re.sub(r'<script[^>]*>.*?</script>', '', html_content, flags=re.DOTALL | re.IGNORECASE)
    html_content = re.sub(r'<style[^>]*>.*?</style>', '', html_content, flags=re.DOTALL | re.IGNORECASE)
    
    # Remove HTML tags
    text_content = re.sub(r'<[^>]+>', ' ', html_content)
    
    # Clean up whitespace
    text_content = re.sub(r'\s+', ' ', text_content).strip()
    
    return text_content

def calculate_avg_sentence_length(text: str) -> float:
    """Calculate average sentence length for content analysis"""
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if s.strip()]
    
    if not sentences:
        return 0
    
    total_words = sum(len(sentence.split()) for sentence in sentences)
    return total_words / len(sentences)

# Additional JavaScript for enhanced UX
additional_js = Script("""
    // Enhanced content interaction functions
    function downloadContent(filename) {
        // Create download functionality
        const content = document.querySelector('.export-content textarea').value;
        const blob = new Blob([content], { type: 'text/plain' });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
        window.URL.revokeObjectURL(url);
    }
    
    function copyAllContent() {
        // Copy all content to clipboard
        const textareas = document.querySelectorAll('.export-content textarea');
        let allContent = '';
        textareas.forEach(textarea => {
            allContent += textarea.value + '\\n\\n';
        });
        
        navigator.clipboard.writeText(allContent).then(() => {
            console.log('✅ Content copied to clipboard');
        });
    }
    
    // Enhanced workflow state management
    function trackAgentProgress(agentType, iteration, score) {
        console.log(`🤖 ${agentType} - Iteration ${iteration}: ${score}/100`);
        
        // Update agent status badge
        const badge = document.getElementById('agent-badge');
        if (badge) {
            badge.textContent = `${agentType} Active`;
            badge.className = 'badge-warning badge-sm ml-2';
        }
    }
    
    function completeAgentOptimization(agentType, finalScore) {
        console.log(`✅ ${agentType} optimization complete: ${finalScore}/100`);
        
        // Update agent status
        const badge = document.getElementById('agent-badge');
        if (badge) {
            badge.textContent = `${agentType} Complete`;
            badge.className = 'badge-success badge-sm ml-2';
        }
        
        decrementActiveAgents();
    }
    
    // Auto-refresh for long-running operations
    function startProgressTracking(operationType) {
        const interval = setInterval(() => {
            console.log(`⏳ ${operationType} in progress...`);
            
            // Check if operation completed
            const results = document.getElementById('agent-workspace');
            if (results && results.innerHTML.includes('Optimization Complete')) {
                clearInterval(interval);
                console.log('✅ Operation completed');
            }
        }, 5000);
        
        // Auto-clear after 5 minutes
        setTimeout(() => clearInterval(interval), 300000);
    }
""")

# Run the application
if __name__ == "__main__":
    import uvicorn
    
    logger.info("🚀 Starting Enhanced ING SEO App with Multi-Agent System...")
    logger.info(f"Azure AI Endpoint: {AZURE_AI_ENDPOINT}/openai/deployments/gpt-4o")
    logger.info(f"SERP API Key configured: {'Yes' if SERPAPI_KEY else 'No'}")
    logger.info(f"Data directory: {DATA_DIR.absolute()}")
    
    # Create required subdirectories
    for subdir in ["keywords", "serp_analysis", "competitor_content", "optimization_iterations", "status_files"]:
        (DATA_DIR / subdir).mkdir(exist_ok=True)
        logger.info(f"✅ Data directory ready: {subdir}")
    
    logger.info("🤖 Multi-agent content optimization system initialized")
    logger.info("🎯 Ready for sub-intent analysis and stream selection")
    
    uvicorn.run(app, host="0.0.0.0", port=8005)
