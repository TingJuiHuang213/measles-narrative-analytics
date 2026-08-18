import pandas as pd
import glob
import os

# 設定資料夾路徑（假設是當前資料夾）
folder_path = '.'

# 找所有 reddit_ 開頭的 CSV 檔案
csv_files = glob.glob(os.path.join(folder_path, 'reddit_*.csv'))

all_data = []

for file in csv_files:
    try:
        # 檢查檔案是否為空
        if os.path.getsize(file) == 0:
            print(f"⚠️ 跳過空檔案: {file}")
            continue
        
        df = pd.read_csv(file)
        if df.empty:
            print(f"⚠️ 跳過無資料檔案: {file}")
            continue
        
        df['source_file'] = os.path.basename(file)  # 記錄來源檔名
        all_data.append(df)
    
    except Exception as e:
        print(f"❌ 無法讀取 {file}: {e}")

# 合併
if all_data:
    combined_df = pd.concat(all_data, ignore_index=True)
    combined_df.to_csv('reddit_all_combined.csv', index=False)
    print(f"✅ 合併完成！共 {len(combined_df)} 筆資料，輸出為 reddit_all_combined.csv")
else:
    print("❌ 沒有可合併的 CSV 檔案")
