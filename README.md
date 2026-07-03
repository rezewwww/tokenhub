---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 4907675479a42a174722c6bdc00e990b_72b0c42975ef11f19641525400d9a7a1
    ReservedCode1: O3WARItZX1dMWh5ozAf3DzgcahY/PI3z5jhLrf1rfz+v38CtrqVf2pcZ99ZirnGZklOSi6LvvHCt1OmH9r69C0tKmMDO5comvg12c6DQrQ6sMKUWnOU9HPliMOt7zblyb20lUKci/fc2W0CuS6xpg5gDDkLnPRGBKqi1z/VDOOTKbcFjHrK5TQ2OeKo=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 4907675479a42a174722c6bdc00e990b_72b0c42975ef11f19641525400d9a7a1
    ReservedCode2: O3WARItZX1dMWh5ozAf3DzgcahY/PI3z5jhLrf1rfz+v38CtrqVf2pcZ99ZirnGZklOSi6LvvHCt1OmH9r69C0tKmMDO5comvg12c6DQrQ6sMKUWnOU9HPliMOt7zblyb20lUKci/fc2W0CuS6xpg5gDDkLnPRGBKqi1z/VDOOTKbcFjHrK5TQ2OeKo=
---

# TokenHub - AI API 中转站

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-green.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)](https://www.docker.com/)

一个开源的 AI API 中转站项目，支持 OpenAI、Anthropic Claude、Google Gemini、DeepSeek 等主流大模型 API的统一接入与管理。支持用户注册、API Key 管理、用量计费、支付宝当面付充值。

## 功能特性

- **多模型支持** - OpenAI GPT-4/4o、Claude 3.5/Gemini/DeepSeek 等
- **OpenAI 兼容** - 使用标准 OpenAI SDK 或 curl 直接调用
- **用户系统** - 注册登录、API Key 管理、用量明细
- **计费系统** - 按 token 计费，支持自定义定价
- **充值功能** - Mock 支付（开发测试）和支付宝当面付（生产环境）
- **限流熔断** - 防止 API 滥用和后端服务保护
- **双数据库** - 支持 SQLite（开箱即用）和 PostgreSQL（生产推荐）

## 快速开始

### 方式一：直接运行（开发测试）

```bash
# 克隆项目
git clone https://github.com/yourusername/tokenhub.git
cd tokenhub

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 填入你的 API Key

# 启动服务
python app.py
```

浏览器访问 http://localhost:5000

### 方式二：Docker 部署（推荐生产）

```bash
git clone https://github.com/yourusername/tokenhub.git
cd tokenhub

# 配置环境变量
cp .env.example .env
# 编辑 .env 填入你的 API Key

# 启动服务
docker compose up -d
```

浏览器访问 http://localhost:5000

## 使用流程

1. 打开 http://localhost:5000
2. 注册第一个账号（自动成为管理员）
3. 左侧菜单 → API Keys → 创建新 Key
4. 左侧菜单 → 充值中心 → 充值余额
5. 使用 API Key 调用接口

## API 调用示例

### cURL

```bash
curl http://localhost:5000/v1/chat/completions \
  -H "Authorization: Bearer sk-your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o-mini",
    "messages": [{"role": "user", "content": "Hello!"}]
  }'
```

### Python SDK

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:5000/v1",
    api_key="sk-your-api-key"
)

response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "Hello!"}]
)
print(response.choices[0].message.content)
```

## 接入支付宝当面付

### 1. 申请签约

1. 打开 [支付宝开放平台](https://b.alipay.com/) 扫码登录
2. 搜索「当面付」→ 点击「立即签约」
3. 填写信息并上传身份证
4. 签约后在开发者中心获取：
   - APP ID
   - 应用私钥
   - 支付宝公钥

### 2. 配置环境变量

编辑 `.env`：

```ini
ALIPAY_APP_ID=你的APPID
ALIPAY_PRIVATE_KEY=-----BEGIN RSA PRIVATE KEY-----\n你的私钥内容\n-----END RSA PRIVATE KEY-----
ALIPAY_PUBLIC_KEY=-----BEGIN PUBLIC KEY-----\n支付宝公钥\n-----END PUBLIC KEY-----
ALIPAY_SANDBOX=false
```

重启服务后，充值页面自动启用真实支付宝扫码支付。

> 未配置支付宝时自动使用 Mock 支付模式，不影响开发测试。

## 项目结构

```
tokenhub/
├── app.py                   # Flask 主程序
├── app_modern.py            # FastAPI 现代化入口
├── models.py                # 数据库模型
├── index.html               # 前端页面
├── alipay_f2f.py            # 支付宝当面付模块
├── requirements.txt         # Python 依赖
├── Dockerfile               # Docker 构建配置
├── Dockerfile.production    # 生产构建配置
├── docker-compose.production.yml
├── .env.example             # 环境变量模板
├── config/
│   ├── settings.py          # 统一配置管理
│   ├── constants.py         # 常量定义
│   ├── performance.py       # 性能配置
│   └── tasks.py             # Celery 异步任务
├── src/
│   ├── api/
│   │   ├── auth.py          # 认证 API
│   │   └── base.py          # 路由基类
│   ├── core/
│   │   ├── router.py        # 智能路由与负载均衡
│   │   ├── cache.py         # Redis 缓存与会话管理
│   │   ├── plugin.py        # 插件系统
│   │   ├── security.py      # 安全中心
│   │   ├── webhook.py       # Webhook 事件系统
│   │   ├── multitenancy.py  # 多租户与计费
│   │   ├── modern.py        # 现代化组件
│   │   ├── database.py      # 数据库工具
│   │   └── model_optimizer.py # 模型推理优化
│   └── utils/
│       ├── sdk_generator.py # SDK 自动生成
│       ├── migration.py     # 数据库迁移与备份
│       ├── performance.py   # 性能工具
│       └── security.py      # 安全工具
├── tests/
│   ├── conftest.py
│   └── test_auth.py
├── scripts/
│   ├── deploy.sh            # 一键部署脚本
│   └── init_db.py           # 数据库初始化
├── LICENSE                  # MIT 开源协议
├── CONTRIBUTING.md          # 贡献指南
├── CHANGELOG.md             # 更新日志
└── README.md                # 项目文档
```

## 技术栈

- **后端**: Flask 3.0+
- **数据库**: SQLite / PostgreSQL
- **认证**: JWT + bcrypt
- **AI SDK**: openai-python, anthropic
- **支付**: 支付宝当面付 API
- **部署**: Docker, Gunicorn

## 配置参考

### 常用环境变量

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `OPENAI_API_KEY` | OpenAI API Key | - |
| `ANTHROPIC_API_KEY` | Anthropic API Key | - |
| `SECRET_KEY` | JWT 签名密钥 | 自动生成 |
| `DB_TYPE` | 数据库类型 (sqlite/postgresql) | sqlite |
| `ALIPAY_SANDBOX` | 支付宝沙箱模式 | false |

完整配置见 `.env.example`。

## 开发

### 本地开发

```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 运行
python app.py
```

### 运行测试

```bash
pip install pytest
pytest
```

## License

本项目基于 [MIT License](LICENSE) 开源。

## 贡献

欢迎提交 Issue 和 Pull Request！请参阅 [CONTRIBUTING.md](CONTRIBUTING.md) 了解贡献指南。
*（内容由AI生成，仅供参考）*
