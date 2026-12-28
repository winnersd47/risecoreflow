"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { TrendingUp, Rocket, ArrowRight, CalendarDays, BarChart3, FlaskConical } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function OnboardingPage() {
  const router = useRouter();
  const [step, setStep] = useState(0);

  return (
    <div className="min-h-screen flex items-center justify-center px-4" style={{ background: "#07060d" }}>
      <div className="w-full max-w-md">

        {/* Logo */}
        <div className="text-center mb-8">
          <Link href="/">
            <div className="inline-flex items-center gap-2.5 mb-2">
              <div className="w-9 h-9 rounded-xl flex items-center justify-center"
                style={{ background: "linear-gradient(135deg, #f59e0b22, #6366f122)", border: "1px solid #f59e0b44" }}>
                <TrendingUp className="w-5 h-5" style={{ color: "#f59e0b" }} />
              </div>
              <span className="font-bold text-lg"
                style={{ background: "linear-gradient(90deg, #f59e0b, #a78bfa)", WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent" }}>
                RiseCoreFlow
              </span>
            </div>
          </Link>
        </div>

        {/* Progress */}
        <div className="flex items-center gap-2 mb-8">
          {[0, 1].map(i => (
            <div key={i} className="flex-1 h-1 rounded-full"
              style={{ background: i <= step ? "#f59e0b" : "#1e1c38", transition: "background 0.3s" }} />
          ))}
        </div>

        {/* Step 0: Welcome */}
        {step === 0 && (
          <div className="text-center space-y-6">
            <div className="w-16 h-16 rounded-2xl flex items-center justify-center mx-auto"
              style={{ background: "rgba(245,158,11,0.1)", border: "1px solid rgba(245,158,11,0.3)" }}>
              <Rocket className="w-8 h-8" style={{ color: "#f59e0b" }} />
            </div>
            <div>
              <h1 className="text-2xl font-bold mb-2" style={{ color: "#ede8ff" }}>Добро пожаловать!</h1>
              <p style={{ color: "#6b6885" }}>Всё настроено. Покажу что здесь есть.</p>
            </div>

            <div className="text-left space-y-3">
              {[
                { icon: CalendarDays, color: "#6366f1", label: "Контент-план", desc: "AI пишет посты под твою аудиторию" },
                { icon: BarChart3,    color: "#f59e0b", label: "AARRR метрики", desc: "Growth Engine покажет где деньги" },
                { icon: FlaskConical, color: "#a78bfa", label: "A/B тесты", desc: "Байесовская статзначимость" },
              ].map(({ icon: Icon, color, label, desc }) => (
                <div key={label} className="flex items-center gap-3 p-3 rounded-xl"
                  style={{ background: "#0d0b18", border: "1px solid #1e1c38" }}>
                  <div className="w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0"
                    style={{ background: color + "15", border: `1px solid ${color}33` }}>
                    <Icon className="w-4 h-4" style={{ color }} />
                  </div>
                  <div>
                    <div className="text-sm font-medium" style={{ color: "#ede8ff" }}>{label}</div>
                    <div className="text-xs" style={{ color: "#6b6885" }}>{desc}</div>
                  </div>
                </div>
              ))}
            </div>

            <Button className="w-full" size="lg" onClick={() => setStep(1)}>
              Дальше <ArrowRight className="w-4 h-4 ml-1" />
            </Button>
            <button onClick={() => router.push("/projects")}
              className="text-sm" style={{ color: "#3d3a5c", background: "none", border: "none", cursor: "pointer" }}>
              Пропустить
            </button>
          </div>
        )}

        {/* Step 1: Create first project */}
        {step === 1 && (
          <div className="text-center space-y-6">
            <div className="w-16 h-16 rounded-2xl flex items-center justify-center mx-auto"
              style={{ background: "rgba(16,185,129,0.1)", border: "1px solid rgba(16,185,129,0.3)" }}>
              <span className="text-2xl">📁</span>
            </div>
            <div>
              <h1 className="text-2xl font-bold mb-2" style={{ color: "#ede8ff" }}>Создай первый проект</h1>
              <p className="text-sm" style={{ color: "#6b6885" }}>
                Проект = твой продукт или канал. Укажи название, Telegram-канал и сайт — платформа возьмёт контекст сама.
              </p>
            </div>

            <div className="p-4 rounded-xl text-left space-y-2"
              style={{ background: "#0d0b18", border: "1px solid #1e1c38" }}>
              <p className="text-xs font-semibold uppercase tracking-wider" style={{ color: "#6b6885" }}>Что заполнить:</p>
              {[
                ["Название", "OmniMindFlow, RiseCoreFlow..."],
                ["Telegram-канал", "@твой_канал"],
                ["Волна запуска", "Wave 1 — идея/MVP, Wave 2 — первые продажи"],
              ].map(([k, v]) => (
                <div key={k} className="flex justify-between text-xs">
                  <span style={{ color: "#ede8ff" }}>{k}</span>
                  <span style={{ color: "#6b6885" }}>{v}</span>
                </div>
              ))}
            </div>

            <div className="flex gap-3">
              <Button variant="ghost" onClick={() => setStep(0)} className="flex-1">← Назад</Button>
              <Button onClick={() => router.push("/projects/new")} className="flex-1" size="lg">
                Создать проект →
              </Button>
            </div>
            <button onClick={() => router.push("/projects")}
              className="text-sm" style={{ color: "#3d3a5c", background: "none", border: "none", cursor: "pointer" }}>
              Позже, сначала посмотрю
            </button>
          </div>
        )}

      </div>
    </div>
  );
}
