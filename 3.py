import pandas as pd
import numpy as np

# -----------------------------
# ⚙️ 설정
# -----------------------------
input_file = "tourism_clusters_hierarchical_2km_with_centrality.xlsx"
output_file = "tourism_clusters_hierarchical_2km_with_centrality_zsigmoid2.xlsx"

# -----------------------------
# 1️⃣ 데이터 불러오기
# -----------------------------
df = pd.read_excel(input_file)
print(f"✅ 데이터 불러오기 완료: {df.shape}")

# -----------------------------
# 2️⃣ Z-score + Sigmoid 정규화 함수 정의
# -----------------------------
def zscore_sigmoid_scale(series):
    """Z-score 표준화 후 Sigmoid 변환 → 0~1 스케일"""
    s = series.replace([np.inf, -np.inf], np.nan).fillna(0)
    mean, std = s.mean(), s.std()
    if std == 0:
        return np.full(len(s), 0.5)  # 모든 값이 동일할 때는 중간값 반환
    z = (s - mean) / std
    scaled = 1 / (1 + np.exp(-z))  # Sigmoid 변환
    return np.clip(scaled, 0, 1)

# -----------------------------
# 3️⃣ 중심성 정규화
# -----------------------------
df["Closeness"] = zscore_sigmoid_scale(df["Closeness"])
df["Betweenness"] = zscore_sigmoid_scale(df["Betweenness"])
df["Eigenvector"] = zscore_sigmoid_scale(df["Eigenvector"])

# -----------------------------
# 4️⃣ 종합 중심성 계산 (0~1 범위 유지)
# -----------------------------
# 비율: Eigenvector 0.4, Closeness 0.3, Betweenness 0.3
df["Overall_Centrality_raw"] = (
    0.3 * df["Closeness"] +
    0.2 * df["Betweenness"] +
    0.5 * df["Eigenvector"]
)

# Overall도 같은 방식(Z-score + Sigmoid)으로 정규화
df["Overall_Centrality"] = zscore_sigmoid_scale(df["Overall_Centrality_raw"])

# -----------------------------
# 5️⃣ 불필요한 중간 열 제거
# -----------------------------
df = df.drop(columns=["Overall_Centrality_raw"], errors="ignore")

# -----------------------------
# 6️⃣ 결과 저장
# -----------------------------
df.to_excel(output_file, index=False)
print(f"💾 Z-score + Sigmoid 정규화 완료: {output_file}")

# -----------------------------
# 7️⃣ 결과 미리보기
# -----------------------------
print("\n📊 중심성 컬럼 예시:")
print(df[["Closeness", "Betweenness", "Eigenvector", "Overall_Centrality"]].head(10))
