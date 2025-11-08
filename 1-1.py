import pandas as pd
import numpy as np
from scipy.cluster.hierarchy import linkage, fcluster
import folium
import matplotlib.cm as cm
import matplotlib.colors as colors

# -----------------------------
# ⚙️ 설정
# -----------------------------
input_file = "merged_with_kakao_latlon_filled_google.xlsx"
dist_file = "distance_matrix_2km.npy"
max_distance = 2000  # 군집 내 최대 거리 (m)
output_file = "tourism_clusters_hierarchical_2km.csv"
output_map = "tourism_clusters_hierarchical_2km_map.html"

# -----------------------------
# 1️⃣ 데이터 & 거리 행렬 불러오기
# -----------------------------
data = pd.read_excel(input_file)
data = data.dropna(subset=["latitude", "longitude"])
dist_matrix = np.load(dist_file)
print(f"✅ 데이터 및 거리 행렬 로드 완료: {data.shape}, 거리 크기={len(dist_matrix)}")

# -----------------------------
# 2️⃣ 계층적 군집화
# -----------------------------
from scipy.cluster.hierarchy import linkage, fcluster

print("📍 계층적 군집화 중...")
Z = linkage(dist_matrix, method="complete")
labels = fcluster(Z, t=max_distance, criterion="distance")
data["cluster_id"] = labels.astype(int)
print(f"✅ 총 군집 수: {len(set(labels))}")

# -----------------------------
# 3️⃣ 군집별 요약 정보 계산
# -----------------------------
cluster_counts = data.groupby("cluster_id")["place_name"].count().rename("place_count")
data = data.merge(cluster_counts, on="cluster_id", how="left")

category_avg = (
    data.groupby("category")["place_name"].count().rename("total_category_count").reset_index()
)
avg_per_cluster = (
    data.groupby("category")["cluster_id"].nunique().rename("n_clusters").reset_index()
)
category_avg = category_avg.merge(avg_per_cluster, on="category")
category_avg["avg_per_cluster"] = (
    category_avg["total_category_count"] / category_avg["n_clusters"]
)

cluster_cat = (
    data.groupby(["cluster_id", "category"])["place_name"]
    .count()
    .rename("cat_count")
    .reset_index()
)
cluster_cat = cluster_cat.merge(category_avg[["category", "avg_per_cluster"]], on="category")
cluster_cat["density_ratio"] = cluster_cat["cat_count"] / cluster_cat["avg_per_cluster"]

frequent_category = (
    cluster_cat.loc[cluster_cat.groupby("cluster_id")["density_ratio"].idxmax(), 
                    ["cluster_id", "category"]]
    .rename(columns={"category": "frequent_category"})
)
data = data.merge(frequent_category, on="cluster_id", how="left")

# -----------------------------
# 4️⃣ 시각화
# -----------------------------
print("🗺️ 지도 시각화 중...")

center_lat, center_lon = data["latitude"].mean(), data["longitude"].mean()
m = folium.Map(location=[center_lat, center_lon], zoom_start=12, tiles="cartodb positron")

unique_clusters = sorted(data["cluster_id"].unique())
colormap = cm.get_cmap("tab20", len(unique_clusters))
norm = colors.Normalize(vmin=0, vmax=len(unique_clusters) - 1)

for i, cluster_id in enumerate(unique_clusters):
    cluster_data = data[data["cluster_id"] == cluster_id]
    color = colors.to_hex(colormap(norm(i)))

    # 같은 군집은 선으로 연결
    if len(cluster_data) > 1:
        coords = cluster_data[["latitude", "longitude"]].to_numpy().tolist()
        folium.PolyLine(locations=coords, color=color, weight=2, opacity=0.6).add_to(m)

    for _, row in cluster_data.iterrows():
        popup_html = f"""
        <b>{row['place_name']}</b><br>
        📍 <b>Category:</b> {row['category']}<br>
        🏷️ <b>Cluster:</b> {row['cluster_id']}<br>
        👥 <b>Total Places:</b> {row['place_count']}<br>
        🔹 <b>Frequent Category:</b> {row['frequent_category']}
        """
        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=4,
            color=color,
            fill=True,
            fill_opacity=0.9,
            popup=folium.Popup(popup_html, max_width=250)
        ).add_to(m)

# -----------------------------
# 5️⃣ 저장
# -----------------------------
data.to_csv(output_file, index=False, encoding="utf-8-sig")
m.save(output_map)

print(f"\n✅ 군집 생성 및 지도 저장 완료!")
print(f"📄 데이터: {output_file}")
print(f"🗺️ 지도: {output_map}")
