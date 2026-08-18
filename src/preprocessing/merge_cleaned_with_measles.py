import pandas as pd

# 讀取原本的 Excel（measles）
measles_df = pd.read_excel("Measles data processed - 692c8f6d-722d-48c6-98b2-814cb3a3f406.xlsx", engine="openpyxl")

# 讀取清洗後的 reddit 資料
reddit_df = pd.read_csv("reddit_pneumonic_plague_cleaned.csv")

# 確保欄位一致，補齊缺的欄位
for col in measles_df.columns:
    if col not in reddit_df.columns:
        reddit_df[col] = None

# 重整欄位順序為與 measles_df 一樣
reddit_df = reddit_df[measles_df.columns]

# 合併
combined_df = pd.concat([measles_df, reddit_df], ignore_index=True)

# 輸出
combined_df.to_excel("combined_cleaned_data.xlsx", index=False)

print("✅ 合併完成！輸出為 combined_cleaned_data.xlsx")
