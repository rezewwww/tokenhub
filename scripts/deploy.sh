#!/bin/bash

set -e

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}开始部署 TokenHub...${NC}"

# 检查环境变量
if [ ! -f .env ]; then
    echo -e "${RED}错误: .env 文件不存在${NC}"
    echo "请复制 .env.example 并配置环境变量"
    exit 1
fi

# 加载环境变量
export $(grep -v '^#' .env | xargs)

# 停止现有服务
echo -e "${YELLOW}停止现有服务...${NC}"
docker-compose down || true

# 拉取最新代码
echo -e "${YELLOW}拉取最新代码...${NC}"
git pull origin main

# 构建镜像
echo -e "${YELLOW}构建 Docker 镜像...${NC}"
docker-compose build

# 启动服务
echo -e "${YELLOW}启动服务...${NC}"
docker-compose up -d

# 等待服务启动
echo -e "${YELLOW}等待服务启动...${NC}"
sleep 10

# 检查服务状态
echo -e "${YELLOW}检查服务状态...${NC}"
docker-compose ps

# 运行数据库迁移
echo -e "${YELLOW}运行数据库迁移...${NC}"
docker-compose exec app python -m flask db upgrade

# 清理旧镜像
echo -e "${YELLOW}清理旧镜像...${NC}"
docker image prune -f

echo -e "${GREEN}部署完成！${NC}"
echo -e "服务地址: http://localhost:5000"
echo -e "API 文档: http://localhost:5000/docs"
