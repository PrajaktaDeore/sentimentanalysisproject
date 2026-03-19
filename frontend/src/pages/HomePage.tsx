import { useEffect, useMemo, useState } from 'react'

type CompanySentimentRow = {
  stock_name: string
  headline_count: number
  final_sentiment: number
  sentiment_label: string
  sentiment_model: string | null
}

const apiBaseUrl = 'http://127.0.0.1:8000'

function sentimentTone(score: number) {
  if (score > 0) return 'positive'
  if (score < 0) return 'negative'
  return 'neutral'
}

function sentimentEmoji(label: string) {
  if (label === 'positive') return '🍬'
  if (label === 'negative') return '🍋'
  return '🍦'
}

function HomePage() {
  const [rows, setRows] = useState<CompanySentimentRow[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false

    async function loadData() {
      setLoading(true)
      setError('')

      try {
        const response = await fetch(`${apiBaseUrl}/api/company-sentiment/`)
        const payload = await response.json()

        if (!response.ok || payload.status !== 'success') {
          throw new Error(payload.message || 'Unable to load sentiment overview')
        }

        if (!cancelled) {
          setRows(payload.data ?? [])
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Something went wrong while loading the data')
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    void loadData()

    return () => {
      cancelled = true
    }
  }, [])

  const totalHeadlines = useMemo(
    () => rows.reduce((sum, row) => sum + row.headline_count, 0),
    [rows],
  )
  const averageSentiment = useMemo(
    () => (rows.length ? rows.reduce((sum, row) => sum + row.final_sentiment, 0) / rows.length : 0),
    [rows],
  )
  const positiveCount = rows.filter((row) => sentimentTone(row.final_sentiment) === 'positive').length
  const neutralCount = rows.filter((row) => sentimentTone(row.final_sentiment) === 'neutral').length
  const negativeCount = rows.filter((row) => sentimentTone(row.final_sentiment) === 'negative').length
  const maxHeadlineCount = Math.max(...rows.map((row) => row.headline_count), 1)
  const pieTotal = Math.max(positiveCount + neutralCount + negativeCount, 1)
  const positiveSlice = (positiveCount / pieTotal) * 100
  const neutralSlice = (neutralCount / pieTotal) * 100
  const pieChartStyle = {
    background: `conic-gradient(
      #68d8b6 0% ${positiveSlice}%,
      #ffd96b ${positiveSlice}% ${positiveSlice + neutralSlice}%,
      #ff8ea1 ${positiveSlice + neutralSlice}% 100%
    )`,
  }

  return (
    <section className="page page-home">
      <div className="hero-panel">
        <div className="hero-copy">
          <p className="eyebrow">Home</p>
          <h2>Track market mood, news drivers, and analyst reasoning in one place.</h2>
          <p className="lead">
            This dashboard is designed for quick stock-level monitoring across Bronze, Silver,
            and Gold layers, with sentiment scoring and research analyst synthesis flowing into a
            readable report.
          </p>
          <div className="hero-actions">
            <a className="button button-primary" href="/report">
              Open Report Page
            </a>
          </div>
        </div>

        <div className="hero-card">
          <p className="card-label">Sentiment Mix</p>
          <div className="pie-chart-wrap">
            <div className="pie-chart" style={pieChartStyle} aria-label="Sentiment pie chart">
              <div className="pie-chart-hole">
                <strong>{pieTotal}</strong>
                <span>Stocks</span>
              </div>
            </div>
            <div className="pie-legend">
              <div className="pie-legend-item">
                <span className="legend-dot positive-dot" aria-hidden="true" />
                <span>Positive: {positiveCount}</span>
              </div>
              <div className="pie-legend-item">
                <span className="legend-dot neutral-dot" aria-hidden="true" />
                <span>Neutral: {neutralCount}</span>
              </div>
              <div className="pie-legend-item">
                <span className="legend-dot negative-dot" aria-hidden="true" />
                <span>Negative: {negativeCount}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="home-metrics-grid">
        <article className="metric-card">
          <p className="card-label">Overview</p>
          <h3>{totalHeadlines}</h3>
          <p>Total processed headlines</p>
        </article>

        <article className="metric-card">
          <p className="card-label">Average Signal</p>
          <h3>{averageSentiment.toFixed(2)}</h3>
          <p>Normalized sentiment score across tracked stocks</p>
        </article>

        <article className="metric-card">
          <p className="card-label">Signal Mix</p>
          <h3>
            {positiveCount} / {neutralCount} / {negativeCount}
          </h3>
          <p>Positive, neutral, and negative stock signals</p>
        </article>
      </div>

      <div className="home-charts-grid">
        <article className="chart-card">
          <div className="chart-card-header">
            <div>
              <p className="card-label">Information Graph</p>
              <h3>Company Sentiment Score</h3>
            </div>
          </div>

          {loading ? <div className="chart-empty">Loading chart...</div> : null}
          {error ? <div className="chart-empty error">{error}</div> : null}

          {!loading && !error ? (
            <div className="bar-chart">
              {rows.map((row) => {
                const height = Math.max(Math.abs(row.final_sentiment) * 100, 8)
                const tone = sentimentTone(row.final_sentiment)
                return (
                  <div className="bar-group" key={row.stock_name}>
                    <div className="bar-track">
                      <div
                        className={`sentiment-bar ${tone}`}
                        style={{ height: `${height}%` }}
                        title={`${row.stock_name}: ${row.final_sentiment.toFixed(2)}`}
                      />
                    </div>
                    <span className="bar-value">
                      {sentimentEmoji(tone)} {row.final_sentiment.toFixed(2)}
                    </span>
                    <span className="bar-label">{row.stock_name}</span>
                  </div>
                )
              })}
            </div>
          ) : null}
        </article>

        <article className="chart-card">
          <div className="chart-card-header">
            <div>
              <p className="card-label">Information Graph</p>
              <h3>Headline Coverage by Stock</h3>
            </div>
          </div>

          {loading ? <div className="chart-empty">Loading chart...</div> : null}
          {!loading && !error ? (
            <div className="coverage-list">
              {rows.map((row) => (
                <div className="coverage-row" key={row.stock_name}>
                  <div className="coverage-meta">
                    <span>{row.stock_name}</span>
                    <strong>{row.headline_count}</strong>
                  </div>
                  <div className="coverage-track">
                    <div
                      className="coverage-fill"
                      style={{ width: `${(row.headline_count / maxHeadlineCount) * 100}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          ) : null}
        </article>
      </div>

    </section>
  )
}

export default HomePage
