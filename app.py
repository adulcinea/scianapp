import streamlit as st
import pandas as pd
import networkx as nx
from pyvis.network import Network
from pathlib import Path
import tempfile
from typing import Optional, Dict, Iterable, Set


def resolve_intermediate_dir() -> Path:
    """
    Devuelve la ruta a 'intermediate_data'. Busca en:
    - Carpeta hermana a este archivo (.. / intermediate_data)
    - Carpeta actual del proceso (./intermediate_data)
    - Carpeta actual del archivo (./intermediate_data)
    """
    here = Path(__file__).resolve().parent
    candidates = [
        here / "intermediate_data",              # 1) local a la app (autocontenida)
        here.parent / "intermediate_data",        # 2) raíz del repo
        Path.cwd() / "intermediate_data",         # 3) cwd
    ]
    for c in candidates:
        if c.exists():
            return c
    # Si no existe, devolvemos la del repo por defecto
    return here.parent / "intermediate_data"


DATA_DIR = resolve_intermediate_dir()


@st.cache_data(show_spinner=False)
def load_level_data(level: int):
    nodes_path = DATA_DIR / f"l{level}_nodes.parquet"
    edges_path = DATA_DIR / f"l{level}_edges.parquet"
    if not nodes_path.exists() or not edges_path.exists():
        raise FileNotFoundError(
            f"No se encontraron archivos parquet para el nivel {level}. Esperados: {nodes_path}, {edges_path}"
        )
    df_nodes = pd.read_parquet(nodes_path)
    df_edges = pd.read_parquet(edges_path)
    for col in ("SCIAN_ID", "DESCRIPTOR"):
        if col not in df_nodes.columns:
            raise ValueError(f"Falta columna '{col}' en nodos nivel {level}")
    for col in ("FROM", "TO", "WEIGHT"):
        if col not in df_edges.columns:
            raise ValueError(f"Falta columna '{col}' en aristas nivel {level}")
    # Normaliza a str ids para evitar discrepancias
    df_nodes["SCIAN_ID"] = df_nodes["SCIAN_ID"].astype(str)
    df_edges["FROM"] = df_edges["FROM"].astype(str)
    df_edges["TO"] = df_edges["TO"].astype(str)
    return df_nodes, df_edges


def label_for(node_id: str, id2desc: Dict[str, str]) -> str:
    return f"{node_id} - {id2desc.get(node_id, '')}".strip()


def build_graph(center_ids: Iterable[str], df_nodes: pd.DataFrame, df_edges: pd.DataFrame,
                mode: str, topn: int, min_weight: Optional[float]) -> Network:
    id2desc = {str(row.SCIAN_ID): str(row.DESCRIPTOR) for _, row in df_nodes.iterrows()}
    G = nx.DiGraph()

    centers = [str(c) for c in center_ids]
    for center in centers:
        center_label = id2desc.get(center, center)
        G.add_node(center, label=center_label, color='orange', size=25, title=center_label)

        # Proveedores: edges hacia el centro (p -> c)
        if mode in ("Ambos", "Solo proveedores"):
            prov_df = df_edges[df_edges["TO"] == center].copy()
            if min_weight is not None:
                prov_df = prov_df[prov_df["WEIGHT"] >= float(min_weight)]
            prov_df = prov_df.sort_values("WEIGHT", ascending=False).head(topn)
            for _, r in prov_df.iterrows():
                pid = str(r["FROM"])  # proveedor
                plabel = label_for(pid, id2desc)
                G.add_node(pid, label=plabel, color='blue', size=15, title=plabel)
                G.add_edge(pid, center, value=float(r["WEIGHT"]), title=f"Coeficiente: {float(r['WEIGHT']):.4f}")

        # Clientes: edges desde el centro (c -> cl)
        if mode in ("Ambos", "Solo clientes"):
            cli_df = df_edges[df_edges["FROM"] == center].copy()
            if min_weight is not None:
                cli_df = cli_df[cli_df["WEIGHT"] >= float(min_weight)]
            cli_df = cli_df.sort_values("WEIGHT", ascending=False).head(topn)
            for _, r in cli_df.iterrows():
                cid = str(r["TO"])  # cliente
                clabel = label_for(cid, id2desc)
                G.add_node(cid, label=clabel, color='red', size=15, title=clabel)
                G.add_edge(center, cid, value=float(r["WEIGHT"]), title=f"Coeficiente: {float(r['WEIGHT']):.4f}")

    net = Network(height="800px", width="100%", directed=True)
    net.from_nx(G)
    return net


def build_graph_with_depth(center_ids: Iterable[str], df_nodes: pd.DataFrame, df_edges: pd.DataFrame,
                           direction: str, depth: int, topn: int, min_weight: Optional[float]) -> Network:
    """
    Expande el grafo a partir de center_ids hasta 'depth' capas.
    direction: 'suppliers' (entrantes) o 'clients' (salientes).
    """
    id2desc = {str(row.SCIAN_ID): str(row.DESCRIPTOR) for _, row in df_nodes.iterrows()}
    G = nx.DiGraph()

    prov_colors = ['#1f77b4', '#5dade2', '#aed6f1', '#d6eaf8', '#ebf5fb']
    cli_colors = ['#d62728', '#f1948a', '#f5b7b1', '#fadbd8', '#fdecea']

    centers = [str(c) for c in center_ids]
    for c in centers:
        label = id2desc.get(c, c)
        G.add_node(c, label=label, color='orange', size=25, title=label)

    current: Set[str] = set(centers)
    visited: Set[str] = set(current)
    depth = max(1, min(int(depth), 5))

    for d in range(1, depth + 1):
        next_frontier: Set[str] = set()
        color = prov_colors[min(d-1, len(prov_colors)-1)] if direction == 'suppliers' else cli_colors[min(d-1, len(cli_colors)-1)]

        for node in list(current):
            if direction == 'suppliers':
                df = df_edges[df_edges['TO'] == node].copy()
            else:
                df = df_edges[df_edges['FROM'] == node].copy()

            if min_weight is not None:
                df = df[df['WEIGHT'] >= float(min_weight)]
            df = df.sort_values('WEIGHT', ascending=False).head(topn)

            for _, r in df.iterrows():
                if direction == 'suppliers':
                    src, dst = str(r['FROM']), node
                    nb = src
                else:
                    src, dst = node, str(r['TO'])
                    nb = dst

                if nb not in G:
                    nb_label = id2desc.get(nb, nb)
                    G.add_node(nb, label=nb_label, color=color, size=max(10, 16 - d), title=nb_label)
                G.add_edge(src, dst, value=float(r['WEIGHT']), title=f"Coeficiente: {float(r['WEIGHT']):.4f}")

                if nb not in visited:
                    visited.add(nb)
                    next_frontier.add(nb)

        if not next_frontier:
            break
        current = next_frontier

    net = Network(height="800px", width="100%", directed=True)
    net.from_nx(G)
    return net


def render_pyvis_in_streamlit(net: Network):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".html") as tmp:
        net.save_graph(tmp.name)
        html_content = Path(tmp.name).read_text(encoding="utf-8")
    st.components.v1.html(html_content, height=820, scrolling=True)


def main():
    st.set_page_config(page_title="Explorador SCIAN - MIP", layout="wide")
    st.title("Explorador Interactivo de Actividades SCIAN")
    st.markdown("Selecciona nivel y actividades para visualizar principales proveedores/clientes.")

    with st.sidebar:
        st.header("Controles")
        level = st.selectbox("Nivel SCIAN", options=[1, 2, 3, 4], index=3)

        try:
            df_nodes, df_edges = load_level_data(level)
            options = [f"{row.SCIAN_ID} - {row.DESCRIPTOR}" for _, row in df_nodes.sort_values("DESCRIPTOR").iterrows()]
            option_to_id = {opt: opt.split(" - ", 1)[0] for opt in options}
            selected_opts = st.multiselect("Actividades (SCIAN)", options=options)
            selected_ids = [option_to_id[o] for o in selected_opts]
        except Exception as e:
            st.error(f"Error cargando datos del nivel {level}: {e}")
            st.stop()

        mode = st.radio("Mostrar", options=["Ambos", "Solo proveedores", "Solo clientes"], index=0)
        topn = st.slider("Top N por actividad", min_value=3, max_value=50, value=10, step=1)
        minw = st.number_input("Umbral minimo de peso (opcional)", min_value=0.0, value=0.0, step=0.001, format="%.3f")
        draw = st.button("Dibujar grafo", type="primary")

        st.divider()
        st.subheader("Expansion por profundidad")
        expand_dir_label = st.radio("Direccion", options=["Proveedores de proveedores", "Clientes de clientes"], index=0)
        expand_depth = st.slider("Profundidad (2-5)", min_value=2, max_value=5, value=2, step=1)
        expand_btn = st.button("Expandir a profundidad")

    if draw:
        if not selected_ids:
            st.warning("Selecciona al menos una actividad.")
            return
        net = build_graph(selected_ids, df_nodes, df_edges, mode=mode, topn=topn, min_weight=minw or None)
        render_pyvis_in_streamlit(net)

        with tempfile.NamedTemporaryFile(delete=False, suffix=".html") as tmp:
            net.save_graph(tmp.name)
            html_bytes = Path(tmp.name).read_bytes()
        st.download_button(
            "Descargar HTML del grafo",
            data=html_bytes,
            file_name=f"grafo_sci_an_l{level}.html",
            mime="text/html",
        )

    if expand_btn:
        if not selected_ids:
            st.warning("Selecciona al menos una actividad.")
            return
        direction = 'suppliers' if expand_dir_label.startswith('Proveedores') else 'clients'
        net = build_graph_with_depth(
            center_ids=selected_ids,
            df_nodes=df_nodes,
            df_edges=df_edges,
            direction=direction,
            depth=expand_depth,
            topn=topn,
            min_weight=minw or None,
        )
        render_pyvis_in_streamlit(net)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".html") as tmp:
            net.save_graph(tmp.name)
            html_bytes = Path(tmp.name).read_bytes()
        st.download_button(
            "Descargar HTML del grafo (expansion)",
            data=html_bytes,
            file_name=f"grafo_sci_an_l{level}_expansion.html",
            mime="text/html",
        )


if __name__ == "__main__":
    main()
