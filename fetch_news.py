import json
from datetime import datetime, timezone, timedelta
from urllib.parse import quote
import feedparser
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

class NewsSummary(BaseModel):
    title: str = Field(description="간결하고 명확한 한국어 뉴스 제목")
    summary_lines: list[str] = Field(description="핵심 내용을 담은 3줄 이내의 짧은 요약 문장 리스트 (최대 3개)")
    category: str = Field(description="증시, 금리·환율, 부동산, 산업·기업, 거시경제 중 가장 알맞은 1개")
    link: str = Field(description="원문 기사 URL")
    published: str = Field(description="발행 시각 문자열")

class DailyNewsReport(BaseModel):
    updated_at: str = Field(description="리포트 생성 시각 (KST)")
    items: list[NewsSummary] = Field(description="요약된 주요 경제 뉴스 목록")

def fetch_rss_articles(query: str = "경제 증시 금리 환율", limit: int = 10) -> list[dict]:
    encoded_query = quote(query)
    rss_url = (
        f"https://news.google.com/rss/search?q={encoded_query}&hl=ko&gl=KR&ceid=KR:ko"
    )
    feed = feedparser.parse(rss_url)

    articles = []
    for entry in feed.entries:
        title = (entry.get("title") or "").strip()
        link = (entry.get("link") or "").strip()
        published = (entry.get("published") or "").strip()

        if not title or not link.startswith("http"):
            continue

        articles.append(
            {
                "title": title,
                "link": link,
                "published": published,
            }
        )
        if len(articles) >= limit:
            break

    return articles

def summarize_articles_with_gemini(articles: list[dict]) -> dict:
    client = genai.Client()
    kst = timezone(timedelta(hours=9))
    now_kst = datetime.now(kst).strftime("%Y-%m-%d %H:%M KST")
    prompt = f"""
당신은 바쁜 직장인을 위한 경제 뉴스 에디터입니다.
아래 제공된 뉴스 목록을 바탕으로 중복되거나 광고/단순 시황 중계 성격이 강한 항목은 걸러내고,
가장 중요한 핵심 경제 뉴스 최대 6개를 선별해 요약하세요.
- 각 기사의 summary_lines는 1~3문장으로 작성하되, 각 문장은 한 줄로 읽기 쉽게 짧게 쓰세요.
- 원문 link와 published 값은 입력된 값을 그대로 유지하세요.
- updated_at 값은 "{now_kst}"로 넣으세요.

입력 뉴스 목록:
{json.dumps(articles, ensure_ascii=False, indent=2)}
"""
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=DailyNewsReport,
            temperature=0.2,
        ),
    )
    return response.parsed.model_dump()

def main():
    print("1. 뉴스 수집 중...")
    raw_articles = fetch_rss_articles(query="한국 경제 증시 금리 환율", limit=10)
    print(f"수집된 기사 수: {len(raw_articles)}")
    if not raw_articles:
        return
    print("2. Gemini 요약 중...")
    report_data = summarize_articles_with_gemini(raw_articles)
    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(report_data, f, ensure_ascii=False, indent=2)
    print("3. 완료! 'news.json' 파일이 생성되었습니다.")

if __name__ == "__main__":
    main()

