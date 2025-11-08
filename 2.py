import pandas as pd
import numpy as np
import networkx as nx
import osmnx as ox
from itertools import combinations
from tqdm import tqdm
import os

# -----------------------------
# ⚙️ 설정
# -----------------------------
file_path = "tourism_clusters_hierarchical_2km.csv"
output_excel = "tourism_clusters_hierarchical_2km_with_centrality.xlsx"
graphml_path = "seoul_drive.graphml"  # 캐시용 도로망 파일

# -----------------------------
# 1️⃣ 데이터 불러오기
# -----------------------------
data = pd.read_csv(file_path)
print(f"✅ 데이터 로드 완료: {data.shape}")

# 컬럼 검증 및 정리
required_cols = ["place_name", "address", "category", "latitude", "longitude", 
                 "cluster_id", "place_count", "frequent_category"]
missing = [c for c in required_cols if c not in data.columns]
if missing:
    raise ValueError(f"❌ 누락된 컬럼이 있습니다: {missing}")

# -----------------------------
# 2️⃣ 군집별 중심점 계산
# -----------------------------
clusters = (
    data.groupby("cluster_id")
    .agg(
        centroid_lat=("latitude", "mean"),
        centroid_lon=("longitude", "mean"),
        total_places=("place_count", "first")  # 관광지 개수만 사용
    )
    .reset_index()
)
print(f"✅ 원래 군집 수: {len(clusters)}")

# -----------------------------
# 3️⃣ 서울 외곽 필터링
# -----------------------------
SEOUL_BOUND = {
    "north": 37.7,
    "south": 37.4,
    "east": 127.2,
    "west": 126.7
}

clusters = clusters[
    (clusters["centroid_lat"].between(SEOUL_BOUND["south"], SEOUL_BOUND["north"])) &
    (clusters["centroid_lon"].between(SEOUL_BOUND["west"], SEOUL_BOUND["east"]))
].reset_index(drop=True)

print(f"✅ 서울 내부 군집만 유지: {len(clusters)}개")

# -----------------------------
# 4️⃣ 서울 도로망 불러오기
# -----------------------------
if os.path.exists(graphml_path):
    print("📂 캐시된 서울 도로망 불러오는 중...")
    G = ox.load_graphml(graphml_path)
else:
    print("🌐 OSM에서 서울 도로망 불러오는 중...")
    G = ox.graph_from_place("Seoul, South Korea", network_type="drive")
    ox.save_graphml(G, graphml_path)
    print(f"💾 도로망 저장 완료: {graphml_path}")

print(f"✅ 도로망 노드 수: {len(G.nodes)}, 엣지 수: {len(G.edges)}")

# -----------------------------
# 5️⃣ 군집 중심을 도로망 노드에 매핑
# -----------------------------
print("📍 군집 중심 → 도로망 노드 매핑 중...")
clusters["nearest_node"] = clusters.apply(
    lambda row: ox.distance.nearest_nodes(G, row["centroid_lon"], row["centroid_lat"]),
    axis=1
)
print("✅ 매핑 완료")

# -----------------------------
# 6️⃣ 군집 간 최단거리 계산 (도로망 기반)
# -----------------------------
edges = []
node_index_map = {cid: node for cid, node in zip(clusters["cluster_id"], clusters["nearest_node"])}

print("📏 군집 간 최단거리 계산 중...")
for (i, row1), (j, row2) in tqdm(
    combinations(clusters.iterrows(), 2),
    total=len(clusters) * (len(clusters) - 1) // 2,
    desc="군집 간 거리 계산"
):
    idx_i = node_index_map.get(row1["cluster_id"], None)
    idx_j = node_index_map.get(row2["cluster_id"], None)

    if idx_i is None or idx_j is None:
        continue

    try:
        dist = nx.shortest_path_length(G, idx_i, idx_j, weight="length")
        if np.isfinite(dist) and 0 < dist <= 30000:  # 30km 이하만 유효
            edges.append((row1["cluster_id"], row2["cluster_id"], dist))
    except nx.NetworkXNoPath:
        continue

print(f"✅ 연결된 군집 쌍 수: {len(edges)}")

# -----------------------------
# 7️⃣ 군집 네트워크 생성
# -----------------------------
G_cluster = nx.Graph()
for _, row in clusters.iterrows():
    G_cluster.add_node(
        row["cluster_id"],
        attr_weight=row["total_places"]  # 관광지 수로만 가중치 부여
    )

for a, b, dist in edges:
    G_cluster.add_edge(a, b, weight=dist)

print(f"✅ 네트워크 구성 완료: 노드 {len(G_cluster.nodes())}, 엣지 {len(G_cluster.edges())}")

# -----------------------------
# 8️⃣ 중심성 계산
# -----------------------------
print("📊 중심성 계산 중...")

# Closeness Centrality
closeness = nx.closeness_centrality(G_cluster, distance="weight")

# Betweenness Centrality
betweenness = nx.betweenness_centrality(G_cluster, weight="weight", normalized=True)

# Eigenvector Centrality (관광지 개수 기반 가중치)
attr_weight = nx.get_node_attributes(G_cluster, "attr_weight")
for u, v, d in G_cluster.edges(data=True):
    w_u = attr_weight.get(u, 1)
    w_v = attr_weight.get(v, 1)
    dist = d["weight"]
    if dist <= 0 or not np.isfinite(dist):
        dist = 1e-3
    d["weight"] = max((w_u + w_v) / 2 / (dist + 1), 1e-6)

eigenvector = nx.eigenvector_centrality_numpy(G_cluster, weight="weight")

print("✅ 중심성 계산 완료")

# -----------------------------
# 9️⃣ 결과 병합 및 저장
# -----------------------------
clusters["Closeness"] = clusters["cluster_id"].map(closeness)
clusters["Betweenness"] = clusters["cluster_id"].map(betweenness)
clusters["Eigenvector"] = clusters["cluster_id"].map(eigenvector)

merged = data.merge(
    clusters[["cluster_id", "centroid_lat", "centroid_lon", "Closeness", "Betweenness", "Eigenvector"]],
    on="cluster_id",
    how="left"
)

merged.to_excel(output_excel, index=False)
print(f"💾 결과 저장 완료: {output_excel}")

print("\n📄 미리보기:")
print(merged.head(10))
