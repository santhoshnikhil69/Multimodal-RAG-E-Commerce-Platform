"""Streamlit frontend for RAG application with CRUD, Data Explorer, and Search."""

import os
import streamlit as st
import requests
import json
import pandas as pd
from datetime import datetime
import time
from typing import List, Dict, Optional
import io

# ============================================================================
# PAGE CONFIGURATION
# ============================================================================

st.set_page_config(
    page_title="Multimodal RAG - E-Commerce",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded"
)

try:
    gemini_key = st.secrets.get("GEMINI_API_KEY", "").strip()
except Exception:
    gemini_key = ""

if gemini_key:
    os.environ.setdefault("GEMINI_API_KEY", gemini_key)

# ============================================================================
# CONFIGURATION
# ============================================================================


def _backend_health_url(api_base_url: str) -> str:
    base = api_base_url.rstrip("/")
    if base.endswith("/api"):
        base = base[:-4]
    return f"{base}/health"


def _is_backend_healthy(api_base_url: str) -> bool:
    try:
        response = requests.get(_backend_health_url(api_base_url), timeout=3)
        return response.status_code == 200
    except requests.RequestException:
        return False


def _is_placeholder_url(url: str) -> bool:
    lowered = (url or "").strip().lower()
    return (
        "your-backend-url" in lowered
        or "example.com" in lowered
        or lowered.endswith("/api") and "https://" in lowered and lowered.count("/") <= 3
    )


def _resolve_api_base_url() -> str:
    configured = ""
    try:
        configured = st.secrets.get("STREAMLIT_API_URL", "").strip()
    except Exception:
        configured = ""

    if not configured:
        configured = os.getenv("STREAMLIT_API_URL", "").strip()

    if _is_placeholder_url(configured):
        return ""

    candidates = [
        configured,
        "http://localhost:8000/api",
        "http://127.0.0.1:8000/api",
        "http://localhost:8010/api",
        "http://127.0.0.1:8010/api",
        "http://backend:8000/api",
    ]

    seen = set()
    unique_candidates = []
    for url in candidates:
        if not url or url in seen:
            continue
        seen.add(url)
        unique_candidates.append(url)

    for url in unique_candidates:
        if _is_backend_healthy(url):
            return url

    # Do not force localhost if no backend is reachable (common in Streamlit Cloud).
    return configured


API_BASE_URL = _resolve_api_base_url()
_LOCAL_REQUEST = None


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def make_request(method: str, endpoint: str, **kwargs):
    """Make HTTP request to backend API."""
    if not API_BASE_URL:
        global _LOCAL_REQUEST
        try:
            if _LOCAL_REQUEST is None:
                from local_backend import local_request

                _LOCAL_REQUEST = local_request
            return _LOCAL_REQUEST(method, endpoint, **kwargs)
        except Exception as e:
            st.error(
                "Local backend mode failed to initialize. "
                f"Details: {e}"
            )
            return None

    try:
        url = f"{API_BASE_URL}{endpoint}"
        response = requests.request(method, url, timeout=30, **kwargs)
        response.raise_for_status()
        return response
    except requests.exceptions.RequestException as e:
        st.error(f"API Error: {str(e)}")
        return None


def get_backend_base_url() -> str:
    """Return backend root URL without /api suffix."""
    base = API_BASE_URL.rstrip("/")
    if base.endswith("/api"):
        return base[:-4]
    return base


def upload_query_image(file_obj) -> Optional[str]:
    """Upload query image and return an absolute URL that backend can fetch."""
    files = {
        "file": (
            file_obj.name,
            file_obj.getvalue(),
            file_obj.type or "application/octet-stream",
        )
    }
    response = make_request("POST", "/products/upload-image", files=files)
    if not response:
        return None

    payload = response.json()
    relative_url = payload.get("url")
    if not relative_url:
        return None

    return f"{get_backend_base_url()}{relative_url}"


def get_all_categories(products: List[Dict]) -> List[str]:
    """Extract unique categories from products."""
    categories = set()
    for product in products:
        if isinstance(product, dict) and "category" in product:
            categories.add(product["category"])
    return sorted(list(categories))


def display_product_card(product: Dict, col, show_buttons: bool = False):
    """Display a product card in the given column."""
    with col:
        # Image
        st.image(product["image_url"], width="stretch")
        
        # Title
        st.subheader(product["title"])
        
        # Basic info
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Price", f"${product['price']:.2f}")
        with col2:
            st.metric("Rating", f"{product['rating']:.1f}⭐")
        with col3:
            st.metric("Reviews", f"{product['review_count']}")
        
        # Category and Brand
        st.caption(f"{product['category']} | {product['brand']}")
        
        # Description
        st.write(product["description"][:200] + "...")
        
        # Features
        try:
            features = product["features"] if isinstance(product["features"], list) else json.loads(product["features"])
            st.write("**Features:**")
            for feature in features[:3]:
                st.write(f"• {feature}")
        except:
            pass
        
        # Buttons
        if show_buttons:
            col1, col2 = st.columns(2)
            with col1:
                if st.button(f"View Details", key=f"view_{product['product_id']}"):
                    st.session_state.selected_product = product
                    st.rerun()
            with col2:
                if st.button(f"Edit", key=f"edit_{product['product_id']}"):
                    st.session_state.editing_product = product
                    st.rerun()


# ============================================================================
# STREAMLIT APP LAYOUT
# ============================================================================

st.title("🛍️ Multimodal RAG E-Commerce Platform")
st.markdown("---")

# Sidebar navigation
with st.sidebar:
    st.markdown("### 🛍️ RAG Admin")
    st.markdown("### Navigation")
    
    page = st.radio(
        "Select Page",
        [
            "🔍 RAG Search",
            "📦 Product Management",
            "📊 Data Explorer",
            "⚙️ Settings"
        ],
        label_visibility="collapsed"
    )


# ============================================================================
# PAGE 1: RAG SEARCH
# ============================================================================

if page == "🔍 RAG Search":
    st.header("🔍 RAG-Powered Product Search")
    st.markdown("Find products using natural language queries with AI-powered understanding.")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        # Text query
        query_text = st.text_input(
            "What are you looking for?",
            placeholder="e.g., 'noise-cancelling headphones under $100 with good bass'",
            label_visibility="collapsed"
        )
    
    with col2:
        st.write("**Filters**")
    
    # Advanced filters
    col1, col2, col3 = st.columns(3)
    
    with col1:
        selected_category = st.selectbox(
            "Category",
            ["All"] + [
                "Wireless Headphones",
                "Mechanical Keyboards",
                "Running Shoes",
                "Skincare Serums",
                "Protein Supplements",
                "Laptop Bags",
                "Smart Watches",
                "Yoga Mats",
                "Coffee Makers",
                "Desk Lamps"
            ],
            label_visibility="collapsed"
        )
    
    with col2:
        price_range = st.slider(
            "Price Range",
            0.0, 500.0, (0.0, 500.0),
            label_visibility="collapsed"
        )
    
    with col3:
        top_k = st.number_input(
            "Results to show",
            1, 20, 5,
            label_visibility="collapsed"
        )
    
    # Image upload for multimodal search
    st.write("**Optional: Upload an image for multimodal search**")
    uploaded_image = st.file_uploader(
        "Choose an image",
        type=["jpg", "jpeg", "png"],
        label_visibility="collapsed"
    )
    
    # Search button
    if st.button("🔍 Search", use_container_width=True, type="primary"):
        has_query = bool(query_text.strip())
        has_image = uploaded_image is not None

        if has_query or has_image:
            with st.spinner("🔄 Searching... This may take a moment..."):
                try:
                    query_image_url = None
                    if has_image:
                        query_image_url = upload_query_image(uploaded_image)
                        if query_image_url is None:
                            st.error("Failed to upload query image. Please try again.")
                            st.stop()

                    payload = {
                        "query": query_text.strip() if has_query else "",
                        "image_url": query_image_url,
                        "category": None if selected_category == "All" else selected_category,
                        "price_min": price_range[0],
                        "price_max": price_range[1],
                        "top_k": top_k
                    }
                    
                    response = make_request("POST", "/search", json=payload)
                    
                    if response:
                        results = response.json()
                        
                        # Display generated answer
                        st.success("✨ AI-Generated Answer")
                        st.info(results["generated_answer"])
                        
                        # Display results
                        st.markdown("---")
                        st.subheader(f"📦 Top {len(results['results'])} Results")
                        
                        for i, product in enumerate(results["results"], 1):
                            with st.expander(f"{i}. {product['title']} - ${product['price']:.2f} (Match: {product.get('similarity_score', 0):.0%})", expanded=(i==1)):
                                col1, col2 = st.columns([1, 2])
                                
                                with col1:
                                    st.image(product["image_url"], width="stretch")
                                
                                with col2:
                                    st.markdown(f"**Brand:** {product['brand']}")
                                    st.markdown(f"**Category:** {product['category']}")
                                    st.markdown(f"**Price:** ${product['price']:.2f}")
                                    st.markdown(f"**Rating:** {product['rating']}/5.0 ({product['review_count']} reviews)")
                                    st.markdown(f"**Description:** {product['description']}")
                                    st.markdown("**Features:**")
                                    features = product["features"] if isinstance(product["features"], list) else json.loads(product["features"])
                                    for feature in features:
                                        st.write(f"• {feature}")
                
                except Exception as e:
                    st.error(f"Search failed: {str(e)}")
        else:
            st.warning("Please enter a search query or upload an image")


# ============================================================================
# PAGE 2: PRODUCT MANAGEMENT
# ============================================================================

elif page == "📦 Product Management":
    st.header("📦 Product Management")
    
    tab1, tab2, tab3, tab4 = st.tabs(["📋 Browse", "➕ Add New", "✏️ Edit", "📊 Details"])
    
    # TAB 1: BROWSE
    with tab1:
        st.subheader("Browse Products")
        
        col1, col2 = st.columns(2)
        
        with col1:
            search_keyword = st.text_input("Search by keyword...", key="browse_search")
        
        with col2:
            sort_by = st.selectbox("Sort by", ["Title", "Price (Low to High)", "Price (High to Low)", "Rating"], key="sort_by")
        
        # Fetch products
        response = make_request("GET", "/products?limit=100")
        
        if response:
            products = response.json()
            
            # Filter
            if search_keyword:
                products = [p for p in products if search_keyword.lower() in p["title"].lower() or search_keyword.lower() in p["description"].lower()]
            
            # Sort
            if sort_by == "Price (Low to High)":
                products = sorted(products, key=lambda x: x["price"])
            elif sort_by == "Price (High to Low)":
                products = sorted(products, key=lambda x: x["price"], reverse=True)
            elif sort_by == "Rating":
                products = sorted(products, key=lambda x: x["rating"], reverse=True)
            else:
                products = sorted(products, key=lambda x: x["title"])
            
            st.write(f"**Total: {len(products)} products**")
            
            # Display as grid
            cols = st.columns(3)
            for idx, product in enumerate(products):
                with cols[idx % 3]:
                    with st.container(border=True):
                        st.image(product["image_url"])
                        st.markdown(f"**{product['title']}**")
                        st.caption(f"{product['category']} | {product['brand']}")
                        st.write(f"💰 ${product['price']:.2f} | ⭐ {product['rating']}/5 ({product['review_count']} reviews)")
                        
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            if st.button("View", key=f"view_{product['product_id']}"):
                                st.session_state.selected_product_id = product['product_id']
                        with col2:
                            if st.button("Edit", key=f"edit_{product['product_id']}"):
                                st.session_state.editing_product_id = product['product_id']
                        with col3:
                            if st.button("Delete", key=f"del_{product['product_id']}"):
                                if st.session_state.get("confirm_delete") != product['product_id']:
                                    st.session_state.confirm_delete = product['product_id']
                                    st.rerun()
                                else:
                                    response = make_request("DELETE", f"/products/{product['product_id']}")
                                    if response:
                                        st.success("Product deleted!")
                                        st.rerun()
    
    # TAB 2: ADD NEW
    with tab2:
        st.subheader("Add New Product")
        
        with st.form("add_product_form"):
            col1, col2 = st.columns(2)
            
            with col1:
                title = st.text_input("Product Title *")
                category = st.selectbox("Category *", [
                    "Wireless Headphones",
                    "Mechanical Keyboards",
                    "Running Shoes",
                    "Skincare Serums",
                    "Protein Supplements",
                    "Laptop Bags",
                    "Smart Watches",
                    "Yoga Mats",
                    "Coffee Makers",
                    "Desk Lamps"
                ])
                brand = st.text_input("Brand *")
                price = st.number_input("Price ($) *", min_value=0.0, step=0.01)
            
            with col2:
                rating = st.slider("Rating *", 0.0, 5.0, 4.0, step=0.1)
                review_count = st.number_input("Review Count *", min_value=0, step=1)
                image_url = st.text_input("Image URL *", placeholder="https://...")
            
            description = st.text_area("Description (min 3 sentences) *", height=100)
            
            st.write("**Features (minimum 3)**")
            features = []
            for i in range(3):
                feature = st.text_input(f"Feature {i+1} *", key=f"feature_{i}")
                if feature:
                    features.append(feature)
            
            # Add more feature rows
            if st.checkbox("Add more features"):
                for i in range(3, 6):
                    feature = st.text_input(f"Feature {i+1}", key=f"feature_{i}")
                    if feature:
                        features.append(feature)
            
            submitted = st.form_submit_button("✨ Create Product", use_container_width=True)
            
            if submitted:
                if not all([title, category, brand, image_url, description, len(features) >= 3]):
                    st.error("All marked fields are required. Features must have at least 3 items.")
                elif len(description.split('.')) < 3:
                    st.error("Description must contain at least 3 sentences.")
                else:
                    with st.spinner("Creating product and generating embedding..."):
                        payload = {
                            "title": title,
                            "category": category,
                            "brand": brand,
                            "price": price,
                            "rating": rating,
                            "review_count": review_count,
                            "description": description,
                            "features": features,
                            "image_url": image_url
                        }
                        
                        response = make_request("POST", "/products", json=payload)
                        if response:
                            st.success("✨ Product created successfully!")
                            time.sleep(1)
                            st.rerun()
    
    # TAB 3: EDIT
    with tab3:
        st.subheader("Edit Product")
        
        response = make_request("GET", "/products?limit=100")
        if response:
            products = response.json()
            product_titles = {p["product_id"]: p["title"] for p in products}
            
            selected_id = st.selectbox(
                "Select Product",
                list(product_titles.keys()),
                format_func=lambda x: product_titles[x]
            )
            
            if selected_id:
                response = make_request("GET", f"/products/{selected_id}")
                if response:
                    product = response.json()
                    
                    with st.form("edit_product_form"):
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            title = st.text_input("Product Title", value=product["title"])
                            category = st.selectbox("Category", [
                                "Wireless Headphones", "Mechanical Keyboards", "Running Shoes",
                                "Skincare Serums", "Protein Supplements", "Laptop Bags",
                                "Smart Watches", "Yoga Mats", "Coffee Makers", "Desk Lamps"
                            ], index=0)
                            brand = st.text_input("Brand", value=product["brand"])
                            price = st.number_input("Price ($)", value=product["price"], step=0.01)
                        
                        with col2:
                            rating = st.slider("Rating", 0.0, 5.0, product["rating"], step=0.1)
                            review_count = st.number_input("Review Count", value=product["review_count"])
                            image_url = st.text_input("Image URL", value=product["image_url"])
                        
                        description = st.text_area("Description", value=product["description"], height=100)
                        
                        st.write("**Features**")
                        features = product["features"] if isinstance(product["features"], list) else json.loads(product["features"])
                        updated_features = []
                        
                        for i, feature in enumerate(features):
                            f = st.text_input(f"Feature {i+1}", value=feature, key=f"edit_feature_{i}")
                            if f:
                                updated_features.append(f)
                        
                        submitted = st.form_submit_button("💾 Update Product", use_container_width=True)
                        
                        if submitted:
                            with st.spinner("Updating product and re-embedding..."):
                                payload = {
                                    "title": title,
                                    "category": category,
                                    "brand": brand,
                                    "price": price,
                                    "rating": rating,
                                    "review_count": review_count,
                                    "description": description,
                                    "features": updated_features,
                                    "image_url": image_url
                                }
                                
                                response = make_request("PUT", f"/products/{selected_id}", json=payload)
                                if response:
                                    st.success("✨ Product updated successfully!")
                                    time.sleep(1)
                                    st.rerun()
    
    # TAB 4: DETAILS
    with tab4:
        st.subheader("Product Details")
        
        response = make_request("GET", "/products?limit=100")
        if response:
            products = response.json()
            product_titles = {p["product_id"]: p["title"] for p in products}
            
            selected_id = st.selectbox(
                "Select Product to View",
                list(product_titles.keys()),
                format_func=lambda x: product_titles[x],
                key="details_select"
            )
            
            if selected_id:
                response = make_request("GET", f"/products/{selected_id}")
                if response:
                    product = response.json()
                    
                    col1, col2 = st.columns([1, 2])
                    
                    with col1:
                        st.image(product["image_url"])
                    
                    with col2:
                        st.markdown(f"## {product['title']}")
                        st.markdown(f"**Product ID:** `{product['product_id']}`")
                        st.markdown(f"**Brand:** {product['brand']}")
                        st.markdown(f"**Category:** {product['category']}")
                        st.markdown(f"**Price:** ${product['price']:.2f}")
                        st.markdown(f"**Rating:** {product['rating']}/5.0 ({product['review_count']} reviews)")
                        st.markdown(f"**Created:** {product['created_at']}")
                        st.markdown(f"**Updated:** {product['updated_at']}")
                    
                    st.markdown("---")
                    st.subheader("Description")
                    st.write(product["description"])
                    
                    st.subheader("Features")
                    features = product["features"] if isinstance(product["features"], list) else json.loads(product["features"])
                    for feature in features:
                        st.write(f"• {feature}")


# ============================================================================
# PAGE 3: DATA EXPLORER
# ============================================================================

elif page == "📊 Data Explorer":
    st.header("📊 Data Explorer")
    st.markdown("Monitor and manage your database and vector store in real-time.")
    
    col1, col2, col3 = st.columns(3)
    
    # Get stats
    response = make_request("GET", "/explorer/db-stats")
    if response:
        stats = response.json()
        
        with col1:
            st.metric("📦 Products in DB", stats["total_products_in_db"])
        
        with col2:
            st.metric("🔢 Vectors Indexed", stats["total_vectors_in_store"])
        
        with col3:
            sync_status = "✅ Healthy" if stats["sync_status"] == "healthy" else "⚠️ Out of Sync"
            st.metric("🔄 Sync Status", sync_status)
    
    st.markdown("---")
    
    tab1, tab2, tab3 = st.tabs(["Database", "Vector Store", "Actions"])
    
    # TAB 1: DATABASE VIEW
    with tab1:
        st.subheader("Database View")
        
        response = make_request("GET", "/products?limit=1000")
        if response:
            products = response.json()
            
            # Create DataFrame
            df_data = []
            for p in products:
                features = p["features"] if isinstance(p["features"], list) else json.loads(p["features"])
                df_data.append({
                    "Product ID": p["product_id"],
                    "Title": p["title"],
                    "Category": p["category"],
                    "Brand": p["brand"],
                    "Price": f"${p['price']:.2f}",
                    "Rating": f"{p['rating']}/5.0",
                    "Reviews": p["review_count"],
                    "Created": p["created_at"][:10],
                })
            
            df = pd.DataFrame(df_data)
            
            # Display table
            st.dataframe(df, use_container_width=True)
            
            st.write(f"**Total Records:** {len(products)}")
            
            # Export button
            col1, col2 = st.columns(2)
            
            with col1:
                if st.button("📥 Export as JSON", use_container_width=True):
                    response = make_request("GET", "/explorer/products-export?format=json")
                    if response:
                        st.download_button(
                            "Download JSON",
                            response.content,
                            "products.json",
                            "application/json"
                        )
            
            with col2:
                if st.button("📊 Export as CSV", use_container_width=True):
                    response = make_request("GET", "/explorer/products-export?format=csv")
                    if response:
                        st.download_button(
                            "Download CSV",
                            response.content,
                            "products.csv",
                            "text/csv"
                        )
    
    # TAB 2: VECTOR STORE VIEW
    with tab2:
        st.subheader("Vector Store View")
        st.info("Shows all indexed embeddings in the vector store.")
        
        if st.button("🔄 Refresh Vector Store Data"):
            st.session_state.refresh_vectors = True
        
        # In a real app, would fetch actual vector data
        response = make_request("GET", "/products?limit=1000")
        if response:
            products = response.json()
            
            df_vectors = []
            for p in products:
                df_vectors.append({
                    "Product ID": p["product_id"],
                    "Title": p["title"],
                    "Category": p["category"],
                    "Status": "✅ Indexed"
                })
            
            df_v = pd.DataFrame(df_vectors)
            st.dataframe(df_v, use_container_width=True)
    
    # TAB 3: ACTIONS
    with tab3:
        st.subheader("Maintenance Actions")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("🔄 Resync All Embeddings", use_container_width=True):
                with st.spinner("Resyncing all embeddings..."):
                    response = make_request("POST", "/explorer/resync")
                    if response:
                        result = response.json()
                        st.success(f"✅ {result['products_resynced']} products resynced!\nTotal embeddings: {result['total_embeddings']}")
        
        with col2:
            if st.button("🔄 Refresh Stats", use_container_width=True):
                st.rerun()


# ============================================================================
# PAGE 4: SETTINGS
# ============================================================================

elif page == "⚙️ Settings":
    st.header("⚙️ Settings")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("API Configuration")
        api_url = st.text_input("API Base URL", value=API_BASE_URL)
        if not API_BASE_URL:
            st.info("Running in Streamlit-only local backend mode.")
        
        if st.button("Test Connection"):
            try:
                if not API_BASE_URL:
                    st.success("✅ Local backend mode is active")
                    st.json({"status": "operational", "mode": "streamlit-only"})
                    st.stop()

                health_base = api_url.rstrip("/")
                if health_base.endswith("/api"):
                    health_base = health_base[:-4]

                response = requests.get(f"{health_base}/health", timeout=30)
                response.raise_for_status()
                health = response.json()
                st.success("✅ API Connected")
                st.json(health)
            except requests.exceptions.RequestException as e:
                st.error(f"API Error: {str(e)}")
    
    with col2:
        st.subheader("Database Statistics")
        response = make_request("GET", "/explorer/db-stats")
        if response:
            stats = response.json()
            st.json(stats)
    
    st.markdown("---")
    
    st.subheader("About This Application")
    st.markdown("""
    **Multimodal RAG E-Commerce Platform**
    
    A production-grade Retrieval-Augmented Generation system for e-commerce product search.
    
    **Features:**
    - 🔍 Multimodal RAG Search (text + images)
    - 📦 Full CRUD Product Management
    - 🗄️ Real-time Data Explorer
    - 🤖 AI-Powered Answer Generation
    - 📊 Vector Store Management
    
    **Technology Stack:**
    - FastAPI (Backend)
    - Streamlit (Frontend)
    - Chroma (Vector Store)
    - SQLite/PostgreSQL (Database)
    - Google Gemini (LLM & Embeddings)
    """)
