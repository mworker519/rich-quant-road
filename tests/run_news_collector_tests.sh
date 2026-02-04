#!/bin/bash
# NewsCollector 유닛 테스트 실행 스크립트

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

echo "🧪 NewsCollector 테스트 실행 중..."
echo "=================================="
echo "💡 의존성 설치: pip install -e '.[dev]'"
echo ""

# 통합 테스트 포함 여부 확인
if [ "$1" == "--integration" ] || [ "$1" == "-i" ]; then
    echo "🌐 통합 테스트 포함 (실제 네트워크 연결)"
    python -m pytest tests/test_news_collector.py -v -s --tb=short
else
    echo "📦 단위 테스트만 실행 (통합 테스트 제외)"
    echo "   통합 테스트 포함: $0 --integration"
    python -m pytest tests/test_news_collector.py -m "not integration" -v -s --tb=short
fi

echo ""
echo "✅ 테스트 완료!"
