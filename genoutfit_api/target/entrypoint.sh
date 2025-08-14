#!/bin/sh

# 嚴格模式，若有指令執行失敗則立即退出
set -e

# 可以在這裡加入等待資料庫 (MongoDB, Elasticsearch) 的邏輯
# 例如:
# until nc -z -v -w30 mongodb 27017; do
#  echo "Waiting for MongoDB connection..."
#  sleep 5
# done
#
# until nc -z -v -w30 elasticsearch 9200; do
#  echo "Waiting for Elasticsearch connection..."
#  sleep 5
# done

mkdir -p /logs
mkdir -p /uploads/outfits

# 執行 Dockerfile CMD 中傳入的指令
# "$@" 會將 CMD 的內容 (["uvicorn", "run:app", ...]) 作為參數傳遞給這個腳本
exec "$@"
