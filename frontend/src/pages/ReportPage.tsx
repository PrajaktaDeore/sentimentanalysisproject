import { useEffect, useRef, useState } from 'react'

type AnalystView = {
  executive_summary: string
  sentiment_analysis: string
  risk_assessment: string
  investment_verdict: 'Bullish' | 'Neutral' | 'Bearish' | string
}

type NewsDriver = {
  headline: string
  sentiment_label: string
  sentiment_score: number
  sentiment_confidence: number
}

type FundamentalContext = {
  ticker: string
  current_price: number | null
  pe_ratio: number | null
  earnings_performance: string
}

type SentimentTrend = {
  final_sentiment: number
  sentiment_label: string
  headline_count: number
  sentiment_model: string | null
}

type AnalystReportRow = {
  stock_name: string
  sentiment_trend: SentimentTrend
  key_news_drivers: NewsDriver[]
  fundamental_context: FundamentalContext
  analyst_view: AnalystView
}

const trackedStocks = ['TCS', 'Infosys', 'Wipro', 'HCL Tech', 'Tech Mahindra']
const apiBaseUrl = 'http://127.0.0.1:8000'

function verdictEmoji(verdict: string) {
  if (verdict === 'Bullish') return '🟢'
  if (verdict === 'Bearish') return '🔴'
  return '👍🏻'
}

function sentimentEmoji(label: string) {
  if (label === 'positive') return '📈'
  if (label === 'negative') return '📉'
  return '🧁'
}

function formatNumber(value: number | null) {
  if (value === null || Number.isNaN(value)) return 'N/A'
  return value.toFixed(2)
}

function parseGrowthValue(text: string) {
  const match = text.match(/-?\d+(\.\d+)?/)
  return match ? Number.parseFloat(match[0]) : 0
}

function buildPdfExportUrl(stock: string) {
  return `${apiBaseUrl}/api/export/pdf/?stock=${encodeURIComponent(stock)}`
}

function ReportPage() {
  const [selectedStock, setSelectedStock] = useState('TCS')
  const [isStockMenuOpen, setIsStockMenuOpen] = useState(false)
  const [report, setReport] = useState<AnalystReportRow | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const selectorRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    let cancelled = false

    async function loadReport() {
      setLoading(true)
      setError('')

      try {
        const response = await fetch(
          `${apiBaseUrl}/api/analyst-report/?stock=${encodeURIComponent(selectedStock)}`,
        )
        const payload = await response.json()

        if (!response.ok || payload.status !== 'success') {
          throw new Error(payload.message || 'Unable to load analyst report')
        }

        if (!cancelled) {
          setReport(payload.data?.[0] ?? null)
        }
      } catch (err) {
        if (!cancelled) {
          setReport(null)
          setError(err instanceof Error ? err.message : 'Something went wrong while loading the report')
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    void loadReport()

    return () => {
      cancelled = true
    }
  }, [selectedStock])

  useEffect(() => {
    function handleOutsideClick(event: MouseEvent) {
      if (selectorRef.current && !selectorRef.current.contains(event.target as Node)) {
        setIsStockMenuOpen(false)
      }
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setIsStockMenuOpen(false)
      }
    }

    document.addEventListener('mousedown', handleOutsideClick)
    document.addEventListener('keydown', handleEscape)

    return () => {
      document.removeEventListener('mousedown', handleOutsideClick)
      document.removeEventListener('keydown', handleEscape)
    }
  }, [])

  useEffect(() => {
    setIsStockMenuOpen(false)
  }, [selectedStock])

  function handleSelectStock(stock: string) {
    setSelectedStock(stock)
    setIsStockMenuOpen(false)
  }

  return (
    <section className="page page-report">
      <div className="report-banner candy-banner">
        <div>
          <p className="eyebrow">Report</p>
          <h2>AI-generated equity note for the selected stock.</h2>
        </div>
        <div className="selector-row">
          <div className="stock-selector">
            <div className="search-input-wrap custom-select-wrap" ref={selectorRef}>
              <button
                type="button"
                className="custom-select-trigger"
                onClick={() => setIsStockMenuOpen((open) => !open)}
                aria-haspopup="listbox"
                aria-expanded={isStockMenuOpen}
              >
                <span>{selectedStock}</span>
              </button>
              {isStockMenuOpen ? (
                <div className="custom-select-menu" role="listbox" aria-label="Stock options">
                  {trackedStocks.map((stock) => (
                    <button
                      type="button"
                      key={stock}
                      className={`custom-select-option ${stock === selectedStock ? 'selected' : ''}`}
                      onClick={() => handleSelectStock(stock)}
                    >
                      {stock}
                    </button>
                  ))}
                </div>
              ) : null}
            </div>
          </div>
        </div>
      </div>

      {loading ? <div className="status-panel">Loading {selectedStock} report...</div> : null}
      {error ? <div className="status-panel error">{error}</div> : null}

      {!loading && !error && report ? (
        <div className="report-shell live-report-shell">
          <section className="report-main live-report-main">
            <div className="report-header-card">
              <div>
                <p className="card-label">Executive Snapshot</p>
                <h3>{report.stock_name}</h3>
              </div>
              <div className="report-header-actions">
                <a
                  className="button button-primary report-download-button"
                  href={buildPdfExportUrl(selectedStock)}
                  download
                >
                  Download PDF
                </a>
                <div className="verdict-badge">
                  <span className="badge-emoji" aria-hidden="true">
                    {verdictEmoji(report.analyst_view.investment_verdict)}
                  </span>
                  <strong>{report.analyst_view.investment_verdict}</strong>
                </div>
              </div>
            </div>

            <div className="report-grid report-grid-live">
              <article className="report-card strawberry-card">
                <h4>Executive Summary</h4>
                <p>{report.analyst_view.executive_summary}</p>
              </article>

              <article className="report-card mint-card">
                <h4>Sentiment Analysis</h4>
                <p>{report.analyst_view.sentiment_analysis}</p>
                <div className="metric-strip">
                  <span className="metric-pill">
                    <span className="badge-emoji" aria-hidden="true">
                      {sentimentEmoji(report.sentiment_trend.sentiment_label)}
                    </span>
                    Score: {report.sentiment_trend.final_sentiment.toFixed(2)}
                  </span>
                  <span className="metric-pill">Headlines: {report.sentiment_trend.headline_count}</span>
                </div>
              </article>

              <article className="report-card lemon-card">
                <h4>Risk Assessment</h4>
                <p>{report.analyst_view.risk_assessment}</p>
              </article>

              <article className="report-card cherry-card">
                <h4>Investment Verdict</h4>
                <p className="verdict-line">
                  <span className="badge-emoji" aria-hidden="true">
                    {verdictEmoji(report.analyst_view.investment_verdict)}
                  </span>
                  {report.analyst_view.investment_verdict}
                </p>
              </article>
            </div>

            <div className="news-drivers-panel">
              <div className="report-section-header">
                <p className="card-label">News Sentiment Analysis</p>
                <h3>Top news drivers for {report.stock_name}</h3>
              </div>

              {report.key_news_drivers.length > 0 ? (
                <div className="news-driver-list">
                  {report.key_news_drivers.map((item, index) => (
                    <article className="news-driver-card" key={`${item.headline}-${index}`}>
                      <p className="news-driver-rank">Driver {index + 1}</p>
                      <h4>
                        <span className="badge-emoji" aria-hidden="true">
                          {sentimentEmoji(item.sentiment_label)}
                        </span>
                        {item.headline}
                      </h4>
                      <div className="metric-strip">
                        <span className="metric-pill">Label: {item.sentiment_label}</span>
                        <span className="metric-pill">Score: {item.sentiment_score.toFixed(2)}</span>
                        <span className="metric-pill">Confidence: {item.sentiment_confidence.toFixed(2)}</span>
                      </div>
                    </article>
                  ))}
                </div>
              ) : (
                <div className="status-panel subtle">
                  No processed headlines available yet for {report.stock_name}.
                </div>
              )}
            </div>
          </section>

          <aside className="report-sidebar">
            <p className="card-label">Fundamental Context</p>
            <div className="fundamental-card">
              <h3>{report.fundamental_context.ticker}</h3>
              <ul className="endpoint-list">
                <li>Current Price: {formatNumber(report.fundamental_context.current_price)}</li>
                <li>P/E Ratio: {formatNumber(report.fundamental_context.pe_ratio)}</li>
                <li>{report.fundamental_context.earnings_performance}</li>
                <li>Sentiment Model: {report.sentiment_trend.sentiment_model ?? 'N/A'}</li>
              </ul>

              <div className="fundamental-graph">
                <div className="fundamental-graph-header">
                  <strong>Stock Snapshot</strong>
                  <span>Visual signal</span>
                </div>

                <div className="fundamental-bars">
                  <div className="fundamental-bar-row">
                    <div className="fundamental-bar-meta">
                      <span>Price</span>
                      <strong>{formatNumber(report.fundamental_context.current_price)}</strong>
                    </div>
                    <div className="fundamental-bar-track">
                      <div
                        className="fundamental-bar-fill berry-fill"
                        style={{
                          width: `${Math.min(
                            ((report.fundamental_context.current_price ?? 0) / 3000) * 100,
                            100,
                          )}%`,
                        }}
                      />
                    </div>
                  </div>

                  <div className="fundamental-bar-row">
                    <div className="fundamental-bar-meta">
                      <span>P/E Ratio</span>
                      <strong>{formatNumber(report.fundamental_context.pe_ratio)}</strong>
                    </div>
                    <div className="fundamental-bar-track">
                      <div
                        className="fundamental-bar-fill mint-fill"
                        style={{
                          width: `${Math.min(((report.fundamental_context.pe_ratio ?? 0) / 40) * 100, 100)}%`,
                        }}
                      />
                    </div>
                  </div>

                  <div className="fundamental-bar-row">
                    <div className="fundamental-bar-meta">
                      <span>Earnings Growth</span>
                      <strong>{parseGrowthValue(report.fundamental_context.earnings_performance).toFixed(1)}%</strong>
                    </div>
                    <div className="fundamental-bar-track">
                      <div
                        className={`fundamental-bar-fill ${
                          parseGrowthValue(report.fundamental_context.earnings_performance) >= 0
                            ? 'positive-fill'
                            : 'negative-fill'
                        }`}
                        style={{
                          width: `${Math.min(
                            Math.abs(parseGrowthValue(report.fundamental_context.earnings_performance)) * 4,
                            100,
                          )}%`,
                        }}
                      />
                    </div>
                  </div>

                  <div className="fundamental-bar-row">
                    <div className="fundamental-bar-meta">
                      <span>Sentiment Score</span>
                      <strong>{report.sentiment_trend.final_sentiment.toFixed(2)}</strong>
                    </div>
                    <div className="fundamental-bar-track">
                      <div
                        className={`fundamental-bar-fill ${
                          report.sentiment_trend.final_sentiment > 0
                            ? 'positive-fill'
                            : report.sentiment_trend.final_sentiment < 0
                              ? 'negative-fill'
                              : 'neutral-fill'
                        }`}
                        style={{
                          width: `${Math.min(Math.abs(report.sentiment_trend.final_sentiment) * 100, 100)}%`,
                        }}
                      />
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </aside>
        </div>
      ) : null}
    </section>
  )
}

export default ReportPage
