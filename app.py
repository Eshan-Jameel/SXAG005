"""Main Streamlit application entry point."""
import uuid
import streamlit as st
import streamlit.components.v1 as components
from pyvis.network import Network
import networkx as nx
import PyPDF2

from style_utils import apply_custom_design
from memory_engine import add_to_memory, query_memory, clear_memory, get_memory_count, get_source_stats
from agent import check_for_conflicts, generate_research_response, extract_graph_triplets

# 1. Page Configuration and Styling
st.set_page_config(page_title="MemScholAR", layout="wide", initial_sidebar_state="expanded")
apply_custom_design()

# 2. Session State Initialization
if "messages" not in st.session_state:
    st.session_state.messages = []
if "graph" not in st.session_state:
    st.session_state.graph = nx.Graph()
if "conflict_alert" not in st.session_state:
    st.session_state.conflict_alert = None
if "ingested_count" not in st.session_state:
    st.session_state.ingested_count = get_memory_count()

# 3. Graph Rendering Logic
def render_graph() -> str:
    """Generates the HTML representation of the NetworkX graph with styling."""
    if len(st.session_state.graph.nodes) == 0:
        return "<div style='color: #888; text-align:center; padding-top: 50px;'>Knowledge Graph Empty. Start researching to build the graph.</div>"
    
    try:
        net = Network(height="600px", width="100%", bgcolor="#1e1e1e", font_color="white", directed=False)
        net.from_nx(st.session_state.graph)
        
        # Color nodes by type
        node_colors = {
            'Paper': '#FF6B6B',      # Red
            'Topic': '#4ECDC4',      # Teal
            'Method': '#45B7D1',     # Blue
            'Concept': '#FFA07A',    # Light Salmon
            'Author': '#98D8C8',     # Mint
            'Task': '#F7DC6F',       # Yellow
            'Entity': '#BDB2FF'      # Light Purple
        }
        
        for node in net.nodes:
            node_type = net.get_node(node['id']).get('group', 'Entity')
            node['color'] = node_colors.get(node_type, '#BDB2FF')
            node['size'] = 25
        
        # Style edges
        for edge in net.edges:
            edge['width'] = 2
            edge['color'] = '#888888'
            edge['arrows'] = 'to'
        
        # Physics simulation
        net.repulsion(node_distance=150, spring_length=200, spring_strength=0.05)
        net.show_buttons(filter_=['physics'])
        
        return net.generate_html()
    except Exception as e:
        import sys
        print(f"[GRAPH RENDERING ERROR] {str(e)}", file=sys.stderr)
        # Fallback: save and reload
        try:
            net = Network(height="600px", width="100%", bgcolor="#1e1e1e", font_color="white")
            net.from_nx(st.session_state.graph)
            net.save_graph("temp_graph.html")
            with open("temp_graph.html", "r", encoding="utf-8") as f:
                return f.read()
        except Exception as fallback_error:
            print(f"[GRAPH FALLBACK ERROR] {str(fallback_error)}", file=sys.stderr)
            return f"<div style='color: red; padding: 20px;'>Graph rendering failed: {str(e)}</div>"

# 4. Sidebar: Tools & Ingestion
with st.sidebar:
    st.title("MemScholAR")
    st.caption("Agentic AI with Persistent Memory")
    st.divider()
    
    session_topic = st.text_input("Current Session Topic", "General Research")
    
    st.subheader("Document Ingestion")
    uploaded_files = st.file_uploader("Upload PDFs", type="pdf", accept_multiple_files=True, key="pdf_uploader")
    
    if uploaded_files:
        if st.button("Process & Ingest Documents", type="secondary", key="process_btn"):
            total_chunks = 0
            failed_chunks = 0
            try:
                with st.spinner("Ingesting PDFs into Vector DB..."):
                    for uploaded_file in uploaded_files:
                        pdf_reader = PyPDF2.PdfReader(uploaded_file)
                        text = "".join((page.extract_text() or "") for page in pdf_reader.pages)
                        
                        if not text.strip():
                            st.warning(f"Skipped {uploaded_file.name}: no readable text")
                            continue
                        
                        chunks = [text[i:i+2000] for i in range(0, len(text), 1500)]
                        for chunk in chunks:
                            chunk_text = f"Source: {uploaded_file.name}\nTopic: {session_topic}\n\n{chunk}"
                            success = add_to_memory(
                                text_chunk=chunk_text,
                                metadata={"topic": session_topic, "source": uploaded_file.name, "verified": True},
                                doc_id=str(uuid.uuid4())
                            )
                            if success:
                                total_chunks += 1
                            else:
                                failed_chunks += 1
                
                st.session_state.ingested_count = get_memory_count()
                msg = f"[+] Ingested {total_chunks} chunks. Total in DB: {st.session_state.ingested_count}"
                if failed_chunks > 0:
                    msg += f" ({failed_chunks} chunks failed)"
                st.success(msg)
            except Exception as e:
                st.error(f"Error ingesting files: {str(e)}")
    
    st.divider()
    st.subheader("Memory Management")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Clear All Memory", type="primary", key="clear_btn"):
            if clear_memory():
                st.session_state.messages = []
                st.session_state.graph = nx.Graph()
                st.session_state.conflict_alert = None
                st.session_state.ingested_count = 0
                st.success("Memory cleared.")
            else:
                st.error("Failed to clear memory.")
    
    with col2:
        st.metric("Chunks in DB", st.session_state.ingested_count)
    
    st.divider()
    if st.session_state.ingested_count > 0:
        st.subheader("Database Stats")
        stats = get_source_stats()
        for source, count in stats.items():
            st.progress(count / max(st.session_state.ingested_count, 1), text=f"{source}: {count}")

# 5. Main UI Layout
col1, col2 = st.columns([1.2, 1])

# Left Column: Chat Interface
with col1:
    st.subheader("Research Terminal")
    
    # Display Conflict Alert if triggered
    if st.session_state.conflict_alert and st.session_state.conflict_alert != "CLEAR":
        st.warning(st.session_state.conflict_alert)
    
    # Render chat history
    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
    
    # Chat Input
    user_query = st.chat_input("Ask MemScholAR about your research...")
    
    if user_query and user_query.strip():
        # Append and display user message
        st.session_state.messages.append({"role": "user", "content": user_query})
        with st.chat_message("user"):
            st.markdown(user_query)
        
        try:
            with st.chat_message("assistant"):
                response_placeholder = st.empty()
                
                # Step A: Recall
                with st.spinner("Retrieving from Persistent Memory..."):
                    past_memory = query_memory(user_query, n_results=20)
                
                if not past_memory:
                    response_placeholder.info("No prior context found. Generating response from scratch...")
                
                # Step B: Conflict Detection
                with st.spinner("Analyzing cross-session data..."):
                    conflict_status, is_conflict = check_for_conflicts(user_query, past_memory)
                    st.session_state.conflict_alert = conflict_status
                    if is_conflict:
                        st.warning(f"⚠️ {conflict_status}")
                
                # Step C: Synthesize
                with st.spinner("Synthesizing response..."):
                    response_text, cited_sources = generate_research_response(user_query, past_memory)
                    
                    if not response_text or "❌" in response_text:
                        response_placeholder.error(response_text)
                        st.session_state.messages.pop()  # Remove user message if response failed
                    else:
                        response_placeholder.markdown(response_text)
                        
                        # Show source attribution
                        if cited_sources:
                            with st.expander(f"📚 Sources ({len(cited_sources)})"):
                                for src in cited_sources:
                                    st.caption(src)
                        
                        # Step D: Knowledge Graph Triplet Extraction
                        with st.spinner("Mapping entities to knowledge graph..."):
                            try:
                                triplets = extract_graph_triplets(user_query + " " + response_text[:500], source_docs=past_memory)
                                
                                if triplets:
                                    nodes_added = 0
                                    edges_added = 0
                                    
                                    for t in triplets:
                                        try:
                                            source = t.get('source', '').strip()
                                            target = t.get('target', '').strip()
                                            edge_label = t.get('edge', '').strip()
                                            source_type = t.get('source_type', 'Entity').strip()
                                            target_type = t.get('target_type', 'Entity').strip()
                                            
                                            if source and target:
                                                # Add nodes with type information
                                                if source not in st.session_state.graph:
                                                    st.session_state.graph.add_node(source, group=source_type, title=f"{source_type}: {source}")
                                                    nodes_added += 1
                                                
                                                if target not in st.session_state.graph:
                                                    st.session_state.graph.add_node(target, group=target_type, title=f"{target_type}: {target}")
                                                    nodes_added += 1
                                                
                                                # Add edge if it doesn't exist
                                                if not st.session_state.graph.has_edge(source, target):
                                                    st.session_state.graph.add_edge(source, target, label=edge_label or "related")
                                                    edges_added += 1
                                        except Exception as node_error:
                                            import sys
                                            print(f"[GRAPH NODE ERROR] Failed to add triplet {t}: {str(node_error)}", file=sys.stderr)
                                            continue
                                    
                                    if nodes_added > 0 or edges_added > 0:
                                        st.success(f"✓ Graph updated: +{nodes_added} nodes, +{edges_added} edges")
                                else:
                                    # Triple extraction might return empty list - this is ok
                                    pass
                            except Exception as graph_error:
                                import sys
                                print(f"[GRAPH EXTRACTION ERROR] {str(graph_error)}", file=sys.stderr)
                                st.warning("Note: Graph extraction had issues (graph building is optional)")
                        
                        # Step E: Store new findings (only if response is verified)
                        if not any(phrase in response_text.lower() for phrase in ["not found", "not specified", "not provided", "not mentioned"]):
                            success = add_to_memory(
                                text_chunk=f"Source: Agent Response\nTopic: {session_topic}\n\n{response_text}",
                                metadata={"topic": session_topic, "source": "agent_response", "verified": True},
                                doc_id=str(uuid.uuid4())
                            )
                            if not success:
                                st.warning("⚠️ Could not store response in memory")
                        
                        # Append assistant message to history
                        st.session_state.messages.append({"role": "assistant", "content": response_text})
        
        except Exception as e:
            st.error(f"Error processing query: {str(e)}")
            if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
                st.session_state.messages.pop()

# Right Column: Knowledge Graph Map
with col2:
    st.subheader("Knowledge Graph Map")
    components.html(render_graph(), height=650)
    
    with st.expander("📊 Graph Statistics & Legend"):
        # Statistics
        col_stats1, col_stats2 = st.columns(2)
        with col_stats1:
            st.metric("Nodes", len(st.session_state.graph.nodes))
        with col_stats2:
            st.metric("Edges", len(st.session_state.graph.edges))
        
        st.divider()
        
        # Node type breakdown
        st.subheader("Node Types")
        node_types = {}
        for node in st.session_state.graph.nodes(data=True):
            node_type = node[1].get('group', 'Entity')
            node_types[node_type] = node_types.get(node_type, 0) + 1
        
        if node_types:
            for node_type, count in sorted(node_types.items(), key=lambda x: x[1], reverse=True):
                st.write(f"• **{node_type}**: {count}")
        else:
            st.write("*No nodes in graph yet*")
        
        # Color legend
        st.subheader("Color Legend")
        colors_legend = {
            '🔴 Paper': '#FF6B6B',
            '🟢 Topic': '#4ECDC4',
            '🔵 Method': '#45B7D1',
            '🟠 Concept': '#FFA07A',
            '🟣 Author': '#98D8C8',
            '🟡 Task': '#F7DC6F',
            '⚪ Entity': '#BDB2FF'
        }
        for label, _ in colors_legend.items():
            st.write(label)
