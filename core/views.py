import json, os, time, traceback, re, csv, multiprocessing
import numpy as np
import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize

from django.http import HttpResponse
from django.http import JsonResponse
# from template_generator.parser.ai_to_mokkup import parseToMokkup
from django.views.decorators.csrf import csrf_exempt
from sentence_transformers import SentenceTransformer, util
from .utils import *
import torch
from transformers import AutoTokenizer, AutoModel
from .excel import Excel
from core.processor import Processor

nltk.download('punkt')
nltk.download('stopwords')

def custom_check(request):
    text = "category breakdown"
    title = load_csv("call_center_data.csv")
    desc_map = {key: key for key in title}
    mapping = run_logic(desc_map, text)
    
    return JsonResponse({"data": mapping})


def load_csv(file_name):    
    file_path = os.path.join(os.path.dirname(__file__), 'data', file_name)
    with open(file_path, newline='') as csvfile:
        reader = csv.reader(csvfile)
        headers = next(reader)
        return headers

def get_headers():
    date_cols = []
    date_cols_idx = []
    file_path = os.path.join(os.path.dirname(__file__), 'data', 'call_center_data.csv')
    e = Excel()
    with open(file_path, newline='') as csvfile:
        reader = csv.reader(csvfile)
        column_names = next(reader)
        first_row = next(reader)
        e.data = [first_row]
        headers = {'category': [], 'value': [], 'date': []}
        for idx, val in enumerate(first_row):
            if (val.isdigit()):
                headers['value'].append(column_names[idx])
            else:
                headers['category'].append(column_names[idx])
            date_type, _ = is_date(val)
            if (date_type):
                headers['date'].append((date_type, column_names[idx], idx))
                date_cols.append([val])
                date_cols_idx.append(idx)
        
        for row in reader:
            e.data.append(row)
            for i, pos in enumerate(date_cols_idx):
                date_cols[i].append(row[pos])
    
    e.header_loc = {}
    for i, h in enumerate(column_names):
        e.header_loc[h] = i
    e.column_names = column_names

    return headers, date_cols, e

def self_attention(request):

    # Load pre-trained BERT model (from Hugging Face)
    model_name = "bert-base-uncased"  # You can try "sentence-transformers/all-MiniLM-L6-v2" for faster version
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModel.from_pretrained(model_name, output_attentions=True)

    # Input topic
    topic = "Revenue growth across regions and categories"

    # Tokenize
    inputs = tokenizer(topic, return_tensors="pt")
    outputs = model(**inputs)

    # Extract self-attention weights
    # Shape: (num_layers, batch_size, num_heads, seq_len, seq_len)
    attentions = outputs.attentions

    # Choose the last layer's attention
    last_layer_attention = attentions[-1][0]  # batch_size=1, so index 0
    # Average across heads
    avg_attention = last_layer_attention.mean(dim=0)  # shape: (seq_len, seq_len)

    # Get tokens
    tokens = tokenizer.convert_ids_to_tokens(inputs["input_ids"][0])

    # Pick a word to see its attention scores
    word_index = tokens.index("growth")  # Example: 'growth'
    attention_scores = avg_attention[word_index]

    # Show results
    print(f"Tokens: {tokens}")
    print(f"Attention scores for '{tokens[word_index]}':")
    attention_map_for_growth = {}
    for tok, score in zip(tokens, attention_scores):
        print(f"{tok:15} -> {score.item():.4f}")
        attention_map_for_growth[tok] = score.item() * 100
    
    return JsonResponse({"Tokens": tokens, 'Attention for Growth word': attention_map_for_growth})

def run_logic(descriptor_map, text: str):
    # return JsonResponse({"result": "WORKING"})
    # 1) Configure model and descriptors
    MODEL_NAME = "all-MiniLM-L6-v2"   # compact and fast; switch if you want larger
    model = SentenceTransformer(MODEL_NAME)

    # descriptors -> dashboard element mapping (from our earlier list)
    descriptors = list(descriptor_map.keys())

    # 2) Helper: simple tokenizer (you can replace with spaCy or nltk)
    STOPWORDS = {"the", "a", "an", "and", "or", "of", "in", "to", "for", "with", "on", "by", "across", "at", "is"}
    def tokenize(text):
        # basic tokenization and lowercase
        tokens = re.findall(r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?", text.lower())
        tokens = [t for t in tokens if t not in STOPWORDS]
        return tokens

    # 3) Precompute descriptor embeddings (fast to reuse)
    descriptor_embeddings = model.encode(descriptors, convert_to_tensor=True)

    # 4) Mapping function
    def map_words_to_descriptors(text, top_k=1, threshold=0.30):
        tokens = tokenize(text)
        if not tokens:
            return {}

        token_embeddings = model.encode(tokens, convert_to_tensor=True)

        # cosine similarity matrix: tokens x descriptors
        sims = util.cos_sim(token_embeddings, descriptor_embeddings)  # shape (len(tokens), len(descriptors))
        results = {}
        for i, token in enumerate(tokens):
            row = sims[i].cpu().numpy()  # convert to numpy
            # get top-k indices
            top_indices = np.argsort(-row)[:top_k]
            matches = []
            for idx in top_indices: 
                score = float(row[idx])
                if score >= threshold:
                    desc = descriptors[idx]
                    matches.append({
                        "descriptor": desc,
                        "value": descriptor_map[desc],
                        "score": round(score*100, 4)
                    })
            results[token] = matches  # empty list if below threshold
        return results
    
    mapping = map_words_to_descriptors(text, top_k=5, threshold=0.30)
    return mapping

def run(request):
    print("Calculating similarities")
    headers, date_cols, e = get_headers()
    p = Processor(headers, date_cols, e)

    descriptor_to_element = {
        # Filter
        "filter": "Filter", "search": "Filter", "selection": "Filter", "criteria": "Filter", "segment": "Filter", 
        "drilldown": "Filter", "parameter": "Filter",

        # KPI
        "kpi": "KPI", "target": "KPI", "goal": "KPI", "objective": "KPI", "score": "KPI", 
        "indicator": "KPI", "summary": "KPI", "highlight": "KPI", "performance": "KPI", 
        "revenue": "KPI", "profit": "KPI", "growth": "KPI",

        # Column Chart
        "comparison": "Column chart", "category comparison": "Column chart", "revenue by region": "Column chart", 
        "sales by category": "Column chart", "yearly comparison": "Column chart", "distribution": "Column chart",

        # Line Chart
        "trend": "Line chart", "time series": "Line chart", "growth over time": "Line chart", 
        "performance over months": "Line chart", "forecast": "Line chart", "trajectory": "Line chart", 
        "progression": "Line chart", "evolution": "Line chart", "seasonality": "Line chart",

        # Bar Chart
        "ranking": "Bar chart", "top products": "Bar chart", "sales by region": "Bar chart", 
        "frequency": "Bar chart", "sorted categories": "Bar chart", "horizontal comparison": "Bar chart",

        # Area Chart
        "cumulative trend": "Area chart", "coverage": "Area chart", "stacked growth": "Area chart", 
        "distribution over time": "Area chart",

        # Combo Chart
        "dual metric": "Combo chart", "mixed trend": "Combo chart", "revenue vs profit": "Combo chart", 
        "sales vs cost": "Combo chart", "overlay chart": "Combo chart",

        # Simple Table
        "detailed data": "Simple table", "transaction list": "Simple table", "records": "Simple table", 
        "raw data": "Simple table", "spreadsheet view": "Simple table", "dataset": "Simple table",

        # Pie Chart
        "market share": "Pie chart", "proportion": "Pie chart", "percentage split": "Pie chart", 
        "composition": "Pie chart", "part to whole": "Pie chart",

        # Donut Chart
        "donut": "Donut chart", "share breakdown": "Donut chart", "center value chart": "Donut chart",

        # Hierarchy Table
        "organization hierarchy": "Hierarchy table", "parent child": "Hierarchy table", 
        "category breakdown": "Hierarchy table", "drill structure": "Hierarchy table", 
        "nested view": "Hierarchy table", "rollup": "Hierarchy table",

        # Geomap
        "geography": "Geomap", "regional sales": "Geomap", "territory": "Geomap", 
        "country performance": "Geomap", "state wise": "Geomap", "location": "Geomap", 
        "city view": "Geomap", "spatial map": "Geomap", "choropleth": "Geomap",

        # Treemap
        "category tree": "Treemap", "hierarchy chart": "Treemap", "nested categories": "Treemap", 
        "block view": "Treemap", "cluster layout": "Treemap",

        # Heat Map
        "heatmap": "Heat map", "intensity chart": "Heat map", "density map": "Heat map", 
        "activity grid": "Heat map", "hotspot": "Heat map", "correlation matrix": "Heat map",

        # Funnel Chart
        "sales funnel": "Funnel chart", "conversion funnel": "Funnel chart", 
        "process flow": "Funnel chart", "drop off": "Funnel chart", 
        "pipeline": "Funnel chart", "customer journey": "Funnel chart",

        # Histogram
        "histogram": "Histogram", "distribution": "Histogram", "frequency distribution": "Histogram", 
        "data spread": "Histogram", "probability distribution": "Histogram",

        # Gauge Chart
        "utilization": "Gauge chart", "performance gauge": "Gauge chart", 
        "completion rate": "Gauge chart", "speedometer": "Gauge chart",

        # Scatter Plot
        "correlation": "Scatter plot", "relationship": "Scatter plot", "x vs y": "Scatter plot", 
        "outliers": "Scatter plot", "distribution points": "Scatter plot",

        # Bubble Chart
        "impact analysis": "Bubble chart", "three variable chart": "Bubble chart", 
        "scaled comparison": "Bubble chart", "market impact": "Bubble chart",

        # Waterfall Chart
        "profit breakdown": "Waterfall chart", "step by step change": "Waterfall chart", 
        "gain loss analysis": "Waterfall chart", "movement": "Waterfall chart", 
        "net change": "Waterfall chart", "revenue": "Waterfall chart", "expenses": "Waterfall chart",
        "profit": "Waterfall chart", "sales": "Waterfall chart",

        'Flow':'Sankey chart','Transition':'Sankey chart','Conversion':'Sankey chart','Movement':'Sankey chart','Allocation':'Sankey chart','Distribution':'Sankey chart','Transformation':'Sankey chart','Path':'Sankey chart','Journey':'Sankey chart','Mapping':'Sankey chart','Logistics':'Sankey chart','Supply Chain':'Sankey chart','Segments':'Sankey chart','Clusters':'Sankey chart','Channels':'Sankey chart','Traffic':'Sankey chart','Sources':'Sankey chart','Destinations':'Sankey chart','Shifts':'Sankey chart',
    }
    
    text = "Sentiment Breakdown by Agent"
    headers = {key: key for key in load_csv("call_center_data.csv")}
    title_to_title = {}
    for title in text.split():
        if title not in stopwords.words('english'):
            title_to_title[title] = title
        
    inputs = [(descriptor_to_element, text), (headers, text), (headers, ' '.join(list(headers.keys())))]

    with multiprocessing.Pool(processes=3) as pool:
        results = pool.starmap(run_logic, inputs)

    p.run(results[0], results[1])

    return JsonResponse({"title_to_elements": results[0], "title_to_headers": results[1], "self_map": results[2]})

def compare_title_with_headers(request):
    print("Calculating simarlities with title and headers")
    text = "Sentiment Breakdown by Agent"
    return JsonResponse({"data": get_headers()})
    
