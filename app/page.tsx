export const dynamic = 'force-static';
import Link from "next/link";
import { TrendingUp, Zap, FlaskConical, Megaphone, Swords, Target, Rocket, Users, BarChart3, CalendarDays, ArrowRight, Check, X } from "lucide-react";

async function getPublicStats() {
  try {
    const base = process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3050";
    const res = await fetch(`${base}/api/public/stats`, { cache: "no-store" });
    if (res.ok) return res.json();
  } catch {}
  return { projects: 2, posts: 22, users: 3, experiments: 3 };
}

export default async function LandingPage() {
  const stats = await getPublicStats();

  const features = [
    { icon: CalendarDays, color: "#6366f1", title: "Контент-план + AI", desc: "Генерация постов под профиль аудитории. 1 клик → адаптация под Telegram, Twitter, LinkedIn, Email." },
    { icon: TrendingUp, color: "#f59e0b", title: "Growth Engine", desc: "AARRR метрики, North Star, Viral Coefficient k-factor. Видишь растёт продукт сам или каждый юзер стоит денег." },
    { icon: FlaskConical, color: "#a78bfa", title: "A/B Эксперименты", desc: "Байесовская статзначимость. Знаешь когда данных достаточно для решения — не угадываешь." },
    { icon: Megaphone, color: "#10b981", title: "Campaign Manager", desc: "CAC, ROAS, Attribution по каждому каналу. UTM-builder встроен. Видишь какой канал окупается." },
    { icon: Swords, color: "#06b6d4", title: "Competitive Intel", desc: "Battle Cards по каждому конкуренту. Talking points, слабые стороны, positioning matrix." },
    { icon: Rocket, color: "#f97316", title: "Launch Playbook", desc: "39-пунктовый чеклист запуска: подготовка → день запуска → 72ч после. Best practices от Figma, Notion, Linear." },
  ];

  const comparison = [
    { feature: "Контент-план с AI", rcf: true, notion: "Частично", hubspot: true, excel: false },
    { feature: "Growth Engine (AARRR)", rcf: true, notion: false, hubspot: "Частично", excel: false },
    { feature: "A/B тесты + статзначимость", rcf: true, notion: false, hubspot: true, excel: false },
    { feature: "Campaign Manager + UTM", rcf: true, notion: false, hubspot: true, excel: "Вручную" },
    { feature: "Battle Cards (конкуренты)", rcf: true, notion: "Вручную", hubspot: false, excel: "Вручную" },
    { feature: "Launch Playbook (39 пунктов)", rcf: true, notion: false, hubspot: false, excel: false },
    { feature: "Outreach CRM", rcf: true, notion: "Вручную", hubspot: true, excel: "Вручную" },
    { feature: "ICP Manager", rcf: true, notion: "Вручную", hubspot: "Частично", excel: "Вручную" },
    { feature: "Цена/мес", rcf: "0 – 2 990 ₽", notion: "750 – 1 500 ₽", hubspot: "4 200 – 75 000 ₽", excel: "900 ₽" },
  ];

  const faqs = [
    { q: "Есть ли бесплатный план?", a: "Да. Free план включает 1 проект, до 10 постов, 20 задач и базовую аналитику. Без ограничений по времени." },
    { q: "Нужна ли кредитная карта для регистрации?", a: "Нет. Регистрация бесплатна без карты. Карта нужна только при переходе на Pro план." },
    { q: "Как работает AI генерация контента?", a: "Используем Google Gemini 1.5 Flash (бесплатный API). Нужно вставить ключ из aistudio.google.com — это занимает 2 минуты." },
    { q: "Могу ли я вести несколько проектов?", a: "Free план — 1 проект. Pro план — до 5 проектов. Agency — безлимит." },
    { q: "Есть ли реферальная программа?", a: "Да. Приглашаешь друга — получаешь +7 дней Pro. Ваш приглашённый пригласил кого-то — ещё +3 дня." },
    { q: "Какие платёжные методы будут приняты?", a: "В разработке: карты РФ + СБП (рубли), Visa/Mastercard USD/EUR, USDT/BTC/ETH. Сейчас для оплаты напиши на hello@risecoreflow.com." },
  ];

  return (
    <div style={{ background: "#07060d", color: "#ede8ff", minHeight: "100vh" }}>

      {/* NAV */}
      <nav style={{
        position: "sticky", top: 0, zIndex: 50,
        display: "flex", alignItems: "center", justifyContent: "space-between",
        padding: "1rem 2rem",
        background: "rgba(7,6,13,0.9)", backdropFilter: "blur(12px)",
        borderBottom: "1px solid #1e1c38"
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.625rem" }}>
          <div style={{
            width: "2rem", height: "2rem", borderRadius: "0.5rem",
            display: "flex", alignItems: "center", justifyContent: "center",
            background: "linear-gradient(135deg, #f59e0b22, #6366f122)",
            border: "1px solid #f59e0b44"
          }}>
            <TrendingUp style={{ width: "1rem", height: "1rem", color: "#f59e0b" }} />
          </div>
          <span style={{
            fontWeight: 700, fontSize: "0.875rem",
            background: "linear-gradient(90deg, #f59e0b, #a78bfa)",
            WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent"
          }}>
            RiseCoreFlow
          </span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          <a href="#features" className="hidden sm:block" style={{ fontSize: "0.875rem", padding: "0.5rem 0.75rem", color: "#6b6885", textDecoration: "none" }}>Возможности</a>
          <a href="#pricing" className="hidden sm:block" style={{ fontSize: "0.875rem", padding: "0.5rem 0.75rem", color: "#6b6885", textDecoration: "none" }}>Тарифы</a>
          <a href="#faq" className="hidden sm:block" style={{ fontSize: "0.875rem", padding: "0.5rem 0.75rem", color: "#6b6885", textDecoration: "none" }}>FAQ</a>
          <Link href="/login" style={{ fontSize: "0.875rem", padding: "0.5rem 1rem", borderRadius: "0.5rem", color: "#6b6885", textDecoration: "none", whiteSpace: "nowrap" }}>Войти</Link>
          <Link href="/register" style={{
            fontSize: "0.875rem", padding: "0.5rem 1rem", borderRadius: "0.5rem",
            fontWeight: 600, textDecoration: "none", whiteSpace: "nowrap",
            background: "linear-gradient(135deg, #f59e0b, #d97706)", color: "#07060d"
          }}>
            Начать бесплатно →
          </Link>
        </div>
      </nav>

      {/* HERO */}
      <section style={{ position: "relative", padding: "6rem 2rem 5rem", textAlign: "center", overflow: "hidden" }}>
        <div style={{
          position: "absolute", top: 0, left: 0, right: 0, bottom: 0,
          opacity: 0.4, pointerEvents: "none",
          background: "radial-gradient(ellipse 80% 50% at 50% -20%, rgba(245,158,11,0.12), transparent), radial-gradient(ellipse 50% 40% at 80% 60%, rgba(99,102,241,0.08), transparent)"
        }} />
        <div style={{ position: "relative", maxWidth: "56rem", marginLeft: "auto", marginRight: "auto" }}>
          <div style={{
            display: "inline-flex", alignItems: "center", gap: "0.5rem",
            padding: "0.375rem 0.75rem", borderRadius: "9999px",
            fontSize: "0.75rem", fontWeight: 500, marginBottom: "1.5rem",
            background: "rgba(245,158,11,0.08)", border: "1px solid rgba(245,158,11,0.25)", color: "#f59e0b"
          }}>
            <Zap style={{ width: "0.75rem", height: "0.75rem" }} /> Бесплатно · AI через Google Gemini (нужен ключ)
          </div>
          <h1 style={{ fontSize: "3rem", fontWeight: 700, marginBottom: "1.5rem", lineHeight: 1.25, margin: "0 0 1.5rem" }}>
            Маркетинг AI/SaaS проекта<br />
            <span style={{ background: "linear-gradient(90deg, #f59e0b, #a78bfa)", WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent" }}>
              от идеи до роста
            </span>
          </h1>
          <p style={{ fontSize: "1.25rem", marginBottom: "2.5rem", maxWidth: "42rem", marginLeft: "auto", marginRight: "auto", color: "#6b6885" }}>
            Контент-план с AI, AARRR метрики, A/B тесты, Launch Playbook и Outreach CRM — всё в одном месте для предпринимателей.
          </p>

          <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: "2.5rem", marginBottom: "2.5rem" }}>
            {[
              { label: "инструментов", value: "10" },
              { label: "пунктов в Launch Playbook", value: "39" },
              { label: "минут до запуска", value: "< 5" },
              { label: "бесплатно навсегда", value: "Free" },
            ].map(s => (
              <div key={s.label} style={{ textAlign: "center" }}>
                <div style={{ fontSize: "1.5rem", fontWeight: 700, fontFamily: "monospace", color: "#f59e0b" }}>{s.value}</div>
                <div style={{ fontSize: "0.75rem", color: "#6b6885" }}>{s.label}</div>
              </div>
            ))}
          </div>

          <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: "1rem" }}>
            <Link href="/register" style={{
              padding: "0.875rem 2rem", borderRadius: "0.75rem", fontSize: "1rem",
              fontWeight: 600, textDecoration: "none",
              background: "linear-gradient(135deg, #f59e0b, #d97706)", color: "#07060d",
              boxShadow: "0 0 30px rgba(245,158,11,0.25)"
            }}>
              Начать бесплатно →
            </Link>
            <Link href="/login" style={{
              padding: "0.875rem 2rem", borderRadius: "0.75rem", fontSize: "1rem",
              fontWeight: 600, textDecoration: "none",
              background: "#13112a", border: "1px solid #1e1c38", color: "#ede8ff"
            }}>
              Войти
            </Link>
          </div>
        </div>
      </section>

      {/* TRUST BAR */}
      <section style={{ padding: "1.25rem 2rem", borderTop: "1px solid #1e1c38", borderBottom: "1px solid #1e1c38", background: "#0a0914" }}>
        <div style={{
          maxWidth: "56rem", marginLeft: "auto", marginRight: "auto",
          display: "flex", alignItems: "center", justifyContent: "center",
          gap: "2rem", flexWrap: "wrap"
        }}>
          {["Google Gemini AI", "Anthropic Claude", "Telegram Bot API", "LinkedIn", "ProductHunt", "Hacker News"].map(t => (
            <span key={t} style={{ fontSize: "0.75rem", fontWeight: 500, color: "#8b80b3" }}>{t}</span>
          ))}
        </div>
      </section>

      {/* FEATURES */}
      <section id="features" style={{ padding: "5rem 2rem" }}>
        <div style={{ maxWidth: "64rem", marginLeft: "auto", marginRight: "auto" }}>
          <h2 style={{ fontSize: "1.875rem", fontWeight: 700, textAlign: "center", marginBottom: "1rem", color: "#ede8ff" }}>Всё для продвижения проекта</h2>
          <p style={{ textAlign: "center", marginBottom: "3rem", color: "#6b6885" }}>6 профессиональных инструментов в одном дашборде</p>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "1.25rem" }}>
            {features.map(f => {
              const Icon = f.icon;
              return (
                <div key={f.title} style={{
                  borderRadius: "1rem", padding: "1.25rem",
                  background: "#0d0b18", border: `1px solid ${f.color}1a`
                }}>
                  <div style={{
                    width: "2.25rem", height: "2.25rem", borderRadius: "0.75rem",
                    display: "flex", alignItems: "center", justifyContent: "center",
                    marginBottom: "1rem",
                    background: f.color + "15", border: `1px solid ${f.color}33`
                  }}>
                    <Icon style={{ width: "1rem", height: "1rem", color: f.color }} />
                  </div>
                  <h3 style={{ fontSize: "0.875rem", fontWeight: 600, marginBottom: "0.5rem", color: "#ede8ff" }}>{f.title}</h3>
                  <p style={{ fontSize: "0.75rem", lineHeight: 1.625, color: "#6b6885", margin: 0 }}>{f.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section style={{ padding: "5rem 2rem", background: "#0a0914" }}>
        <div style={{ maxWidth: "48rem", marginLeft: "auto", marginRight: "auto", textAlign: "center" }}>
          <h2 style={{ fontSize: "1.875rem", fontWeight: 700, marginBottom: "3rem", color: "#ede8ff" }}>Как это работает</h2>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "2rem" }}>
            {[
              { step: "01", title: "Добавь проект", desc: "Создай проект, укажи канал и сайт. Платформа подтянет контекст автоматически.", color: "#6366f1" },
              { step: "02", title: "Веди маркетинг", desc: "Генерируй посты AI, запускай A/B тесты, трекай кампании, строй Outreach CRM.", color: "#f59e0b" },
              { step: "03", title: "Расти на данных", desc: "AARRR дашборд покажет что работает. k-factor подскажет куда инвестировать.", color: "#10b981" },
            ].map(s => (
              <div key={s.step}>
                <div style={{ fontSize: "2.25rem", fontWeight: 700, fontFamily: "monospace", marginBottom: "0.75rem", color: s.color + "55" }}>{s.step}</div>
                <h3 style={{ fontSize: "0.875rem", fontWeight: 600, marginBottom: "0.5rem", color: "#ede8ff" }}>{s.title}</h3>
                <p style={{ fontSize: "0.75rem", color: "#6b6885", margin: 0 }}>{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* PROMO BANNER */}
      <section style={{ padding: "3rem 2rem" }}>
        <div style={{
          maxWidth: "42rem", marginLeft: "auto", marginRight: "auto",
          borderRadius: "1rem", padding: "2rem", textAlign: "center",
          background: "linear-gradient(135deg, rgba(245,158,11,0.06), rgba(99,102,241,0.06))",
          border: "1px solid rgba(245,158,11,0.2)"
        }}>
          <div style={{ fontSize: "0.75rem", marginBottom: "0.5rem", color: "#6b6885" }}>Промокод при регистрации</div>
          <div style={{ fontSize: "1.5rem", fontWeight: 700, fontFamily: "monospace", marginBottom: "0.5rem", color: "#f59e0b" }}>RISECOREFLOW</div>
          <div style={{ fontSize: "0.875rem", marginBottom: "1.25rem", color: "#6b6885" }}>30 дней Pro бесплатно · Без карты</div>
          <Link href="/register" style={{
            display: "inline-flex", alignItems: "center", gap: "0.5rem",
            padding: "0.625rem 1.5rem", borderRadius: "0.75rem",
            fontSize: "0.875rem", fontWeight: 600, textDecoration: "none",
            background: "linear-gradient(135deg, #f59e0b, #d97706)", color: "#07060d"
          }}>
            Активировать →
          </Link>
        </div>
      </section>

      {/* PRICING */}
      <section id="pricing" style={{ padding: "5rem 2rem", background: "#0a0914" }}>
        <div style={{ maxWidth: "56rem", marginLeft: "auto", marginRight: "auto" }}>
          <h2 style={{ fontSize: "1.875rem", fontWeight: 700, textAlign: "center", marginBottom: "3rem", color: "#ede8ff" }}>Простые тарифы</h2>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "1.25rem" }}>
            {[
              { name: "Free", price: "0 ₽", period: "навсегда", color: "#6b6885", features: ["1 проект", "10 постов", "20 задач", "Базовая аналитика", "Бот-воронка (шаблон)"], cta: "Начать бесплатно", href: "/register" },
              { name: "Pro", price: "2 990 ₽", period: "/мес", color: "#f59e0b", popular: true, features: ["5 проектов", "AI генерация ∞", "Growth Engine", "A/B Эксперименты", "Campaigns + UTM", "Battle Cards", "ICP Manager", "Launch Playbook", "Outreach CRM ∞"], cta: "Начать Pro", href: "/register" },
              { name: "Agency", price: "9 990 ₽", period: "/мес", color: "#6366f1", features: ["∞ проектов", "5 членов команды (скоро)", "Всё из Pro", "White-label отчёты (скоро)", "Клиентский портал (скоро)", "Приоритетная поддержка"], cta: "Связаться", href: "mailto:hello@risecoreflow.com?subject=Agency Plan" },
            ].map(p => (
              <div key={p.name} style={{
                borderRadius: "1rem", padding: "1.25rem",
                display: "flex", flexDirection: "column", position: "relative",
                background: "#0d0b18",
                border: `2px solid ${(p as any).popular ? "rgba(245,158,11,0.35)" : p.color + "22"}`
              }}>
                {(p as any).popular && (
                  <div style={{
                    position: "absolute", top: "-0.75rem", left: "50%", transform: "translateX(-50%)",
                    padding: "0.25rem 0.75rem", borderRadius: "9999px",
                    fontSize: "0.75rem", fontWeight: 600,
                    background: "linear-gradient(90deg, #f59e0b, #d97706)", color: "#07060d",
                    whiteSpace: "nowrap"
                  }}>
                    Популярный
                  </div>
                )}
                <div style={{ marginBottom: "1rem", marginTop: "0.25rem" }}>
                  <div style={{ fontSize: "0.75rem", fontWeight: 600, marginBottom: "0.25rem", color: p.color }}>{p.name}</div>
                  <div style={{ fontSize: "1.5rem", fontWeight: 700, fontFamily: "monospace", color: "#ede8ff" }}>
                    {p.price}<span style={{ fontSize: "0.875rem", fontWeight: 400, color: "#6b6885" }}>{p.period}</span>
                  </div>
                </div>
                <ul style={{ flex: 1, marginBottom: "1.25rem", padding: 0, listStyle: "none", display: "flex", flexDirection: "column", gap: "0.375rem" }}>
                  {p.features.map(f => (
                    <li key={f} style={{ display: "flex", alignItems: "flex-start", gap: "0.5rem", fontSize: "0.75rem" }}>
                      <Check style={{ width: "0.875rem", height: "0.875rem", flexShrink: 0, marginTop: "0.125rem", color: p.color }} />
                      <span style={{ color: "#ede8ff" }}>{f}</span>
                    </li>
                  ))}
                </ul>
                <Link href={p.href} style={{
                  display: "block", width: "100%", padding: "0.625rem",
                  borderRadius: "0.75rem", fontSize: "0.875rem", fontWeight: 600,
                  textAlign: "center", textDecoration: "none", boxSizing: "border-box",
                  background: (p as any).popular ? "linear-gradient(135deg, #f59e0b, #d97706)" : "#13112a",
                  border: (p as any).popular ? "none" : `1px solid ${p.color}33`,
                  color: (p as any).popular ? "#07060d" : p.color
                }}>
                  {p.cta}
                </Link>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* COMPARISON */}
      <section style={{ padding: "4rem 2rem" }}>
        <div style={{ maxWidth: "56rem", marginLeft: "auto", marginRight: "auto" }}>
          <h2 style={{ fontSize: "1.5rem", fontWeight: 700, textAlign: "center", marginBottom: "2rem", color: "#ede8ff" }}>RiseCoreFlow vs конкуренты</h2>
          <div style={{ borderRadius: "1rem", overflow: "hidden", border: "1px solid #1e1c38" }}>
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ background: "#0d0b18" }}>
                  <th style={{ textAlign: "left", padding: "0.75rem 1.25rem", fontSize: "0.75rem", fontWeight: 500, color: "#3d3a5c" }}>Функция</th>
                  <th style={{ textAlign: "center", padding: "0.75rem", fontSize: "0.75rem", fontWeight: 700, color: "#f59e0b" }}>RiseCoreFlow</th>
                  <th style={{ textAlign: "center", padding: "0.75rem", fontSize: "0.75rem", fontWeight: 400, color: "#6b6885" }}>Notion</th>
                  <th style={{ textAlign: "center", padding: "0.75rem", fontSize: "0.75rem", fontWeight: 400, color: "#6b6885" }}>HubSpot</th>
                  <th style={{ textAlign: "center", padding: "0.75rem", fontSize: "0.75rem", fontWeight: 400, color: "#6b6885" }}>Excel</th>
                </tr>
              </thead>
              <tbody>
                {comparison.map((row, i) => (
                  <tr key={row.feature} style={{ background: i % 2 === 0 ? "#07060d" : "#0a0914", borderTop: "1px solid #1e1c38" }}>
                    <td style={{ padding: "0.625rem 1.25rem", fontSize: "0.75rem", color: "#ede8ff" }}>{row.feature}</td>
                    {[row.rcf, row.notion, row.hubspot, row.excel].map((v, j) => (
                      <td key={j} style={{ padding: "0.625rem 0.75rem", textAlign: "center", fontSize: "0.75rem" }}>
                        {v === true ? <Check style={{ width: "1rem", height: "1rem", marginLeft: "auto", marginRight: "auto", display: "block", color: "#86efac" }} />
                          : v === false ? <X style={{ width: "1rem", height: "1rem", marginLeft: "auto", marginRight: "auto", display: "block", color: "#3d3a5c" }} />
                          : <span style={{ color: "#fcd34d" }}>{v}</span>}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" style={{ padding: "4rem 2rem", background: "#0a0914" }}>
        <div style={{ maxWidth: "42rem", marginLeft: "auto", marginRight: "auto" }}>
          <h2 style={{ fontSize: "1.5rem", fontWeight: 700, textAlign: "center", marginBottom: "2rem", color: "#ede8ff" }}>Часто задаваемые вопросы</h2>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            {faqs.map(faq => (
              <details key={faq.q} style={{ borderRadius: "0.75rem", overflow: "hidden", background: "#0d0b18", border: "1px solid #1e1c38" }}>
                <summary style={{
                  padding: "1rem 1.25rem", fontSize: "0.875rem", fontWeight: 500,
                  cursor: "pointer", listStyle: "none",
                  display: "flex", alignItems: "center", justifyContent: "space-between",
                  color: "#ede8ff"
                }}>
                  {faq.q}
                  <span style={{ color: "#f59e0b" }}>+</span>
                </summary>
                <div style={{ padding: "0 1.25rem 1rem", fontSize: "0.875rem", color: "#6b6885" }}>{faq.a}</div>
              </details>
            ))}
          </div>
        </div>
      </section>

      {/* FINAL CTA */}
      <section style={{ padding: "5rem 2rem", textAlign: "center" }}>
        <div style={{ maxWidth: "36rem", marginLeft: "auto", marginRight: "auto" }}>
          <h2 style={{ fontSize: "1.875rem", fontWeight: 700, marginBottom: "1rem", color: "#ede8ff" }}>Готов начать расти?</h2>
          <p style={{ marginBottom: "2rem", color: "#6b6885" }}>Бесплатно. Без карты. Первый проект за 5 минут.</p>
          <Link href="/register" style={{
            display: "inline-flex", alignItems: "center", gap: "0.5rem",
            padding: "1rem 2rem", borderRadius: "0.75rem", fontSize: "1rem",
            fontWeight: 600, textDecoration: "none",
            background: "linear-gradient(135deg, #f59e0b, #d97706)", color: "#07060d",
            boxShadow: "0 0 40px rgba(245,158,11,0.25)"
          }}>
            Создать бесплатный аккаунт <ArrowRight style={{ width: "1rem", height: "1rem" }} />
          </Link>
        </div>
      </section>

      {/* FOOTER */}
      <footer style={{ padding: "2rem", borderTop: "1px solid #1e1c38" }}>
        <div style={{
          maxWidth: "64rem", marginLeft: "auto", marginRight: "auto",
          display: "flex", alignItems: "center", justifyContent: "space-between",
          flexWrap: "wrap", gap: "1rem"
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <TrendingUp style={{ width: "1rem", height: "1rem", color: "#f59e0b" }} />
            <span style={{
              fontSize: "0.875rem", fontWeight: 700,
              background: "linear-gradient(90deg, #f59e0b, #a78bfa)",
              WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent"
            }}>RiseCoreFlow</span>
          </div>
          <div style={{ display: "flex", gap: "1.25rem", fontSize: "0.75rem" }}>
            {[["Условия", "/terms"], ["Конфиденциальность", "/privacy"], ["Возврат", "/refund"], ["Cookies", "/cookies"]].map(([label, href]) => (
              <Link key={label} href={href} style={{ color: "#3d3a5c", textDecoration: "none" }}>{label}</Link>
            ))}
          </div>
          <div style={{ fontSize: "0.75rem", color: "#3d3a5c" }}>© 2025 RiseCoreFlow</div>
        </div>
      </footer>
    </div>
  );
}
