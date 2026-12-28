"use client";
import { useState } from "react";
import Link from "next/link";
import { TrendingUp } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);

  const inp = { width: "100%", background: "#0d0b18", border: "1px solid #1e1c38", borderRadius: "0.5rem", padding: "0.75rem 1rem", fontSize: "0.875rem", color: "#ede8ff", outline: "none" };

  return (
    <div className="min-h-screen flex items-center justify-center px-4" style={{ background: "#07060d" }}>
      <div className="w-full max-w-sm">
        <div className="text-center mb-8">
          <Link href="/">
            <div className="inline-flex items-center gap-2.5 mb-4">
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
          <h1 className="text-2xl font-bold" style={{ color: "#ede8ff" }}>Восстановить пароль</h1>
          <p className="text-sm mt-1" style={{ color: "#6b6885" }}>Напишем инструкции на почту</p>
        </div>

        {sent ? (
          <div className="text-center space-y-4">
            <div className="text-4xl">📬</div>
            <p style={{ color: "#ede8ff" }}>Письмо отправлено на <strong>{email}</strong></p>
            <p className="text-sm" style={{ color: "#6b6885" }}>
              Если письмо не пришло — напиши нам напрямую:{" "}
              <span style={{ color: "#f59e0b" }}>hello@risecoreflow.com</span>
            </p>
            <Link href="/login">
              <Button variant="ghost" className="w-full mt-2">← Вернуться ко входу</Button>
            </Link>
          </div>
        ) : (
          <div className="space-y-4">
            <div>
              <label className="block text-xs uppercase tracking-wider mb-1.5" style={{ color: "#6b6885" }}>Email</label>
              <input type="email" required value={email} onChange={e => setEmail(e.target.value)}
                placeholder="you@company.com" style={inp}
                onFocus={e => (e.target.style.borderColor = "rgba(245,158,11,0.5)")}
                onBlur={e => (e.target.style.borderColor = "#1e1c38")} />
            </div>

            <div className="text-xs p-3 rounded-lg" style={{ background: "rgba(99,102,241,0.08)", border: "1px solid rgba(99,102,241,0.2)", color: "#a78bfa" }}>
              Сброс пароля сейчас в разработке. Напиши нам на{" "}
              <strong>hello@risecoreflow.com</strong> — поможем вручную в течение часа.
            </div>

            <Button className="w-full" size="lg" onClick={() => email && setSent(true)}>
              Отправить инструкции
            </Button>

            <p className="text-center text-sm" style={{ color: "#6b6885" }}>
              <Link href="/login" style={{ color: "#f59e0b" }}>← Вернуться ко входу</Link>
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
