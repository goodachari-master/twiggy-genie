import React, { useState, useRef } from "react";
import {
  Plus,
  Minus,
  ArrowUpRight,
  Clock,
  Star,
  Leaf,
  ShoppingBag,
  X,
  Check,
  Mic,
  Square,
  Volume2,
  Send,
  Sparkles,
  ChevronRight,
  Users,
  ShieldCheck,
} from "lucide-react";
import { api, money, speak, tr, getLanguage, stopSpeech, beginRecording, audioState } from "./api.js";
export function FoodArt({ kind = 0, large = false }) {
  const palette = [
    ["#dfe8cb", "#527445", "#e28c4b"],
    ["#eee0c9", "#a77038", "#679054"],
    ["#e3e6d0", "#9eaf65", "#c65e37"],
    ["#e8d9cb", "#bd803e", "#557c47"],
  ][kind % 4];
  return (
    <svg
      className={"food-art " + (large ? "large" : "")}
      viewBox="0 0 360 240"
      role="img"
      aria-label={tr("Illustrated meal bowl")}
    >
      <defs>
        <radialGradient id={"plate" + kind}>
          <stop stopColor="#fffdf3" />
          <stop offset="1" stopColor="#dedbcc" />
        </radialGradient>
      </defs>
      <rect width="360" height="240" fill={palette[0]} />
      <path d="M0 200 Q140 100 360 190 V240 H0" fill="#ffffff" opacity=".16" />
      <ellipse
        cx="190"
        cy="172"
        rx="111"
        ry="45"
        fill="#22382b"
        opacity=".12"
      />
      <ellipse
        cx="180"
        cy="123"
        rx="111"
        ry="94"
        fill={"url(#plate" + kind + ")"}
      />
      <ellipse cx="180" cy="123" rx="94" ry="78" fill="#f9f4e4" />
      <ellipse cx="180" cy="123" rx="83" ry="68" fill={palette[1]} />
      {Array.from(
        {
          length: 24,
        },
        (_, i) => {
          const a = i * 2.4,
            r = 15 + (i % 5) * 12;
          return (
            <ellipse
              key={i}
              cx={180 + Math.cos(a) * r}
              cy={123 + Math.sin(a) * r * 0.8}
              rx={13 + (i % 3) * 3}
              ry="9"
              fill={i % 3 ? palette[2] : "#f6df9c"}
              transform={`rotate(${i * 27} ${180 + Math.cos(a) * r} ${123 + Math.sin(a) * r * 0.8})`}
            />
          );
        },
      )}
      {[0, 1, 2, 3, 4, 5, 6, 7].map((i) => (
        <path
          key={i}
          d={`M${130 + i * 10} ${80 + (i % 3) * 30} q-20 -22 4 -29 q20 15 -4 29`}
          fill={i % 2 ? "#41643b" : "#6c8b4a"}
          stroke="#385b34"
          strokeWidth=".7"
        />
      ))}
      <path
        d="M250 161 a20 20 0 0 1 -24 27 l-1 -27z"
        fill="#d9d779"
        stroke="#f3eaa1"
        strokeWidth="4"
      />
      <g fill="#fff1c8">
        {Array.from(
          {
            length: 18,
          },
          (_, i) => (
            <ellipse
              key={i}
              cx={128 + ((i * 31) % 110)}
              cy={79 + ((i * 23) % 88)}
              rx="2"
              ry="1"
              transform={`rotate(${i * 13})`}
            />
          ),
        )}
      </g>
      <path
        d="M36 44 q14 14 28 2 M42 32 q3 17 14 22"
        fill="none"
        stroke="#68865d"
        strokeWidth="3"
      />
      <circle cx="305" cy="190" r="3" fill="#b48048" />
      <circle cx="293" cy="201" r="2" fill="#b48048" />
    </svg>
  );
}
export function Modal({ title, onClose, children }) {
  const ref = useRef(null);
  React.useEffect(() => {
    const d = ref.current;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog ref={ref} className="modal" onCancel={onClose}>
      <div className="modal-heading">
        <h2>{title}</h2>
        <button
          className="icon"
          aria-label={tr("Close dialog")}
          onClick={onClose}
        >
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function RestaurantCard({restaurant: r, index, onOpen}) {
  return <article className="restaurant-card" data-restaurant-id={r.id}>
    <button className="restaurant-open" onClick={onOpen} aria-label={tr("View menu") + ": " + r.name}>
      <div className="restaurant-art"><FoodArt kind={index % 4} /><span className="restaurant-count">{r.matching_dishes} {tr("matching dishes")}</span><small>{tr("Illustration")}</small></div>
      <div className="restaurant-copy"><div className="restaurant-title"><h3>{r.name}</h3><span className="restaurant-rating"><Star size={13}/>{r.rating}</span></div>
        <p>{r.cuisine} · {r.city}</p>
        <div className="restaurant-meta"><span><Clock size={14}/>{r.min_eta}–{r.max_eta} {tr("min")}</span><span>{r.distance_km} km</span></div>
        <div className="restaurant-bottom"><span>{tr("From")} <strong>{money(r.min_total_paise)}</strong><small>{tr("including delivery")}</small></span><span className="menu-link">{tr("View menu")} <ChevronRight size={16}/></span></div>
      </div>
    </button>
  </article>;
}

export function FoodCard({ dish, index, onAdd, disabled }) {
  return (
    <article className="food-card" data-restaurant-id={dish.restaurant_id} data-dish-id={dish.id}>
      <div className="art-wrap">
        <FoodArt kind={index % 4} />
        <span className="diet-label">
          <Leaf size={12} />
          {tr(
                dish.diet === "nonveg"
                  ? "Non-veg"
                  : dish.diet === "eggetarian"
                    ? "Contains egg"
                    : dish.diet === "jain"
                      ? "Jain"
                      : "Vegetarian",
              )}
        </span>
      </div>
      <div className="food-body">
        <div className="rating">
          <Star size={12} fill="currentColor" />
          {(dish.dish_rating ?? dish.rating).toFixed(1)}
        </div>
        <h3>{dish.name}</h3>
        <p>{dish.restaurant}</p>
        <div className="food-meta">
          <span>
            <Clock size={13} />
            {dish.eta_minutes}
            {tr("min")}
          </span>
          <span>
            {tr("Spice")}
            {dish.spice}/5
          </span>
        </div>
        {dish.location_basis === "city centre" && <small className="muted">{tr("Uses city-centre estimate")}</small>}
        <div className="allergens">
          {tr("Listed allergens:")}{" "}
          {dish.allergens == null ? (getLanguage() === "hi" ? "जानकारी उपलब्ध नहीं" : "unknown — do not assume allergen-free") : dish.allergens.length ? dish.allergens.join(", ") : (getLanguage() === "hi" ? "कोई सूचीबद्ध नहीं" : "none listed")}
        </div>
        <div className="food-bottom">
          <div>
            <strong>{money(dish.price_paise)}</strong>
            <small>
              {money(dish.estimated_total_paise)}
              {tr("incl. delivery")}
            </small>
          </div>
          <button
            className="add"
            disabled={disabled}
            onClick={() => onAdd(dish)}
          >
            <Plus size={15} />
            {tr("Add")}
          </button>
        </div>
      </div>
    </article>
  );
}
export function CartPanel({ cart, onEdit, onPreview, busy, group, onShare }) {
  return (
    <section className="cart-panel">
      <div className="section-title">
        <h2>
          <ShoppingBag size={18} />
          {tr("Your food bag")}
        </h2>
        <span className="count">{cart?.items?.length || 0}</span>
      </div>
      {!cart?.items?.length ? (
        <div className="empty-cart">
          <div className="bag-circle">
            <ShoppingBag size={30} />
          </div>
          <h3>{tr("A little room for something good")}</h3>
          <p>{tr("Add a favourite or let Genie find your next one.")}</p>
        </div>
      ) : (
        <>
          <div className="cart-lines">
            {cart.items.map((d) => (
              <div className="cart-line" key={d.key}>
                <div className="cart-thumb">
                  <FoodArt kind={d.spice % 4} />
                </div>
                <div className="cart-line-info">
                  <strong>{d.name}</strong>
                  <small>{money(d.line_total_paise)}</small>
                  {group && <small>{group.members.find(m => m.id === d.user_id)?.name || "Member"}</small>}
                  {group && (
                    <label className="check">
                      <input
                        type="checkbox"
                        checked={d.shared}
                        disabled={busy || d.user_id !== group.viewer_id}
                        onChange={(e) => onShare(d, e.target.checked)}
                      />{" "}
                      {tr("Shared dish")}
                    </label>
                  )}
                  <div className="quantity">
                    <button
                      disabled={busy || (group && d.user_id !== group.viewer_id)}
                      aria-label={"Remove one " + d.name}
                      onClick={() => onEdit(d, d.quantity - 1)}
                    >
                      <Minus size={12} />
                    </button>
                    <span>{d.quantity}</span>
                    <button
                      disabled={busy || (group && d.user_id !== group.viewer_id)}
                      aria-label={"Add one " + d.name}
                      onClick={() => onEdit(d, d.quantity + 1)}
                    >
                      <Plus size={12} />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
          {group && <div className="member-totals">{group.members.map(member => <p key={member.id}>{member.name}: {money(cart.member_totals?.[member.id] || 0)}</p>)}</div>}
          <div className="totals">
            <div>
              <span>{tr("Subtotal")}</span>
              <span>{money(cart.subtotal_paise)}</span>
            </div>
            <div>
              <span>{tr("Delivery")}</span>
              <span>{money(cart.delivery_fee_paise)}</span>
            </div>
            <div>
              <span>{tr("Tax")}</span>
              <span>{tr("Included in prices")}</span>
            </div>
            <div className="total">
              <strong>{tr("Total")}</strong>
              <strong>{money(cart.total_paise)}</strong>
            </div>
          </div>
          <p>{tr("Remaining budget")}: {money(cart.budget_remaining_paise)}</p>
          {cart.location_basis === "city centre" && <p className="cart-note">{tr("Uses city-centre estimate")}</p>}
          <button
            className="primary wide"
            disabled={busy || (group && !group.is_owner)}
            onClick={onPreview}
          >
            {tr("Review order")}
            <ArrowUpRight size={17} />
          </button>
          <p className="cart-note">
            <ShieldCheck size={13} />
            {tr("You confirm before anything is ordered.")}
          </p>
        </>
      )}
    </section>
  );
}
export function Checkout({ preview, onClose, onConfirm, busy, onAddress, onRefresh }) {
  const [stage, setStage] = useState(false),
    [ack, setAck] = useState(false);
  const [now, setNow] = useState(Date.now());
  React.useEffect(() => {
    setStage(false); setAck(false); setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [preview.confirmation_id]);
  const expired = preview.expires_at * 1000 <= now;
  return (
    <Modal
      title={
        tr(stage ? "Confirm the higher amount" : "A quick check before we order")
      }
      onClose={onClose}
    >
      <div className="checkout-items">
        {preview.items.map((i) => (
          <p key={i.key}>
            <span>
              {i.quantity} × {i.name}
            </span>
            <strong>{money(i.line_total_paise)}</strong>
          </p>
        ))}
      </div>
      <div className="checkout-total">
        <span>{tr("Payable total · delivery included")}</span>
        <strong>{money(preview.total_paise)}</strong>
      </div>
      <p>
        <strong>{tr("Deliver to")}</strong>
        <br />
        {preview.address}
      </p>
      <p className="muted">
        {tr("Estimated arrival:")}
        {preview.eta_minutes}
        {tr("minutes · Preview expires in 5 minutes.")}
      </p>
      {stage && (
        <label className="check high">
          <input
            type="checkbox"
            checked={ack}
            onChange={(e) => setAck(e.target.checked)}
          />{" "}
          {tr("I acknowledge the total of")}
          {money(preview.total_paise)}
          {tr(", above ₹2,000.")}
        </label>
      )}
      <button
        className="primary wide"
        disabled={busy || expired || (stage && !ack)}
        onClick={() =>
          preview.requires_high_value_ack && !stage
            ? setStage(true)
            : onConfirm(stage)
        }
      >
        {tr(stage ? "Confirm amount & place order" : "Yes, place this order")}
        <Check size={18} />
      </button>
      <div className="checkout-actions">
        <button className="secondary" disabled={busy} onClick={onClose}>{tr("Edit cart")}</button>
        {onAddress && <button className="secondary" disabled={busy} onClick={onAddress}>{tr("Change address")}</button>}
        {expired && <button className="secondary" disabled={busy} onClick={onRefresh}>{tr("Preview expired — refresh")}</button>}
      </div>
      <p className="muted tiny">
        {tr("Demonstration order. No payment is collected.")}
      </p>
    </Modal>
  );
}
export function VoiceInput({ onText, onError }) {
  const [phase, setPhase] = useState("idle");
  const session = useRef(null), mounted = useRef(true);
  React.useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      const job = session.current;
      session.current = null;
      if (job) {
        clearTimeout(job.timer);
        if (job.recorder) { job.recorder.onstop = null; if (job.recorder.state === "recording") job.recorder.stop(); }
        job.media?.getTracks().forEach(t => t.stop());
        job.release();
      }
    };
  }, []);
  async function start() {
    if (session.current) return;
    const release = beginRecording();
    if (!release) return;
    const job = {release};
    session.current = job;
    setPhase("Starting microphone");
    const cleanup = () => {
      clearTimeout(job.timer);
      job.media?.getTracks().forEach(t => t.stop());
      release();
    };
    try {
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder)
        throw Error("Recording needs localhost or HTTPS and a supported browser. You can always type your message.");
      job.media = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true, noiseSuppression: true}});
      if (!mounted.current || session.current !== job) { cleanup(); return; }
      const mime = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"].find(t => MediaRecorder.isTypeSupported(t));
      const rec = job.recorder = new MediaRecorder(job.media, mime ? {mimeType: mime} : undefined);
      const chunks = [];
      rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
      rec.onerror = () => { job.failed = true; if (mounted.current) onError(Error("Recording failed. Check microphone permission and try again.")); cleanup(); session.current = null; if (mounted.current) setPhase("idle"); };
      rec.onstop = async () => {
        cleanup();
        if (!mounted.current || job.failed || session.current !== job) return;
        setPhase("Transcribing");
        try {
          const body = new FormData();
          body.append("audio", new Blob(chunks, {type: rec.mimeType}), rec.mimeType.includes("mp4") ? "voice.m4a" : "voice.webm");
          const result = await api("voice/transcribe?language=" + getLanguage(), body);
          if (mounted.current && session.current === job) onText(result.text);
        } catch (e) { if (mounted.current) onError(e); }
        finally { if (session.current === job) session.current = null; if (mounted.current) setPhase("idle"); }
      };
      rec.start();
      setPhase("Recording");
      job.timer = setTimeout(() => { if (rec.state === "recording") rec.stop(); }, 45000);
    } catch (e) {
      cleanup();
      if (session.current === job) session.current = null;
      if (mounted.current) { setPhase("idle"); onError(Error(e.name === "NotAllowedError" ? "Microphone permission was denied. Allow it in your browser settings or type instead." : e.message)); }
    }
  }
  return <span className="voice-control">
    <button type="button" className={"icon " + (phase === "Recording" ? "recording" : "")}
      disabled={phase !== "idle" && phase !== "Recording"}
      aria-label={tr(phase === "Recording" ? "Stop recording" : "Record voice locally")}
      onClick={() => phase === "Recording" ? session.current?.recorder.stop() : start()}>
      {phase === "Recording" ? <Square size={17}/> : <Mic size={18}/>}
    </button>
    {phase !== "idle" && <small role="status">{tr(phase)}</small>}
  </span>;
}
export function ChatPanel({
  messages,
  orders = [],
  onSend,
  busy,
  onError,
  onClear,
  compact = false,
}) {
  const [text, setText] = useState("");
  const [sound, setSound] = useState(audioState());
  React.useEffect(() => {
    const changed = () => setSound(audioState());
    const failed = e => onError(Error(e.detail));
    window.addEventListener("twiggy-audio", changed);
    window.addEventListener("twiggy-audio-error", failed);
    return () => { window.removeEventListener("twiggy-audio", changed); window.removeEventListener("twiggy-audio-error", failed); stopSpeech(); };
  }, []);
  const bottom = useRef(null);
  React.useEffect(() => {
    // Effects may return only a cleanup function or undefined. Some browser
    // scroll implementations return a Promise; never return it to React.
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages]);
  return (
    <section className={"chat-panel " + (compact ? "compact" : "")}>
      <div className="chat-heading">
        <div className="genie-icon">
          <Sparkles size={20} />
        </div>
        <div>
          <h2>{tr("Meet Genie")}</h2>
          <p>{tr("Your thoughtful food companion")}</p>
        </div>
        <span className="local-dot">{tr("Cloud AI")}</span>
        <button type="button" className="secondary" onClick={() => { stopSpeech(); onClear(); }}>
          {tr("Clear chat")}
        </button>
      </div>
      <div className="chat-messages">
        {orders.slice(0, 2).map((order) => (
          <div className="tracking-update" key={order.id} role="status">
            <Clock size={14} />
            {tr("Live order #")}
            {order.id.slice(0, 8)}:{" "}
            {getLanguage() === "hi"
              ? tr(order.status)
              : order.status.toLowerCase().replaceAll("_", " ")}
          </div>
        ))}
        {messages.length === 0 && (
          <div className="genie-welcome">
            <h3>{tr("Good food starts with a little conversation.")}</h3>
            <p>
              {tr(
                "Tell me your craving, budget or dietary needs. English or Hinglish works.",
              )}
            </p>
            <div className="prompt-list">
              {[
                "Something spicy under ₹300, no peanuts",
                "Vegetarian lunch within 30 minutes",
                "My usual, please",
              ].map((t) => (
                <button key={t} onClick={() => onSend(tr(t))}>
                  {tr(t)}
                  <ChevronRight size={13} />
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={"message " + m.role}>
            <span className="message-label">
              {m.role === "user" ? "YOU" : "GENIE"}
            </span>
            <p>
              {typeof m.content === "string"
                ? m.content || tr("Thinking…")
                : tr("Thinking…")}
            </p>
            {m.role === "assistant" && m.content && (
              <button
                className="speak icon"
                aria-label={tr(sound.key === String(m.id ?? i) + ":" + getLanguage() ? "Stop speech" : "Read response aloud")}
                disabled={sound.state === "Recording"}
                onClick={() => sound.key === String(m.id ?? i) + ":" + getLanguage() ? stopSpeech() : speak(m.content, m.id ?? i).catch(onError)}
              >
                {sound.key === String(m.id ?? i) + ":" + getLanguage() ? <Square size={14}/> : <Volume2 size={14} />}
              </button>
            )}
            {m.trace?.length > 0 && (
              <details>
                <summary>
                  {m.trace.length}
                  {tr("tool calls · View activity")}
                </summary>
                {m.trace.map((t, j) => (
                  <div className="trace" key={j}>
                    <strong>
                      {t.ok ? "✓" : "!"} {t.tool}
                    </strong>
                    <pre>{JSON.stringify(t.arguments, null, 2)}</pre>
                  </div>
                ))}
              </details>
            )}
            {m.engine && (
              <small className="engine">
                {tr(m.engine === "groq" ? "Groq AI" : m.engine === "cloudflare" ? "Cloudflare Workers AI" : "Ordering workflow")} ·{" "}
                {m.usage?.attempts?.length ? (m.usage.unreported_usage ? "usage partly unreported" : `${m.tokens || 0} tokens`) : (getLanguage() === "hi" ? "कोई मॉडल कॉल नहीं" : "no model call")}
              </small>
            )}
          </div>
        ))}
        <div ref={bottom} />
      </div>
      {sound.state !== "idle" && <div className="audio-status" role="status">{tr(sound.state)}{sound.key && <button type="button" className="secondary" onClick={stopSpeech}>{tr("Stop speech")}</button>}</div>}
      <form
        className="chat-compose"
        onSubmit={(e) => {
          e.preventDefault();
          if (!busy && text.trim()) {
            onSend(text);
            setText("");
          }
        }}
      >
        <VoiceInput onText={setText} onError={onError} />
        <input
          aria-label={tr("Message Genie")}
          placeholder={tr("Ask for something you’ll love…")}
          value={text}
          onChange={(e) => setText(e.target.value)}
          disabled={busy}
        />
        <button
          className="send"
          disabled={busy || !text.trim()}
          aria-label={tr("Send message")}
        >
          <Send size={17} />
        </button>
      </form>
      <p className="chat-footnote">
        {tr("Chat uses Groq or Cloudflare Workers AI. Review your voice transcript before sending.")}
      </p>
    </section>
  );
}
export function OrderCard({ order, onCancel }) {
  const stages = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
  ];
  return (
    <article className="order-card">
      <div className="section-title">
        <div>
          <small>
            {tr("ORDER #")}
            {order.id.slice(0, 8)}
          </small>
          <h3>
            {(order.items || order.quote?.items || [])
              .map((i) => i.name)
              .join(", ") || "Order"}
          </h3>
        </div>
        <strong>{money(order.total_paise)}</strong>
      </div>
      <div className="timeline">
        {stages.map((s, i) => (
          <div
            key={s}
            className={stages.indexOf(order.status) >= i ? "complete" : ""}
          >
            <span>
              {stages.indexOf(order.status) >= i ? <Check size={12} /> : i + 1}
            </span>
            <small>
              {getLanguage() === "hi"
                ? tr(s)
                : s.toLowerCase().replaceAll("_", " ")}
            </small>
          </div>
        ))}
      </div>
      {order.status === "CANCELLED" && <p>{tr("Cancelled")}</p>}
      <p className="muted">
        {order.address}
        {tr("· Simulated delivery")}
      </p>
      {["PLACED", "ACCEPTED"].includes(order.status) && (
        <button className="secondary" onClick={() => onCancel(order.id)}>
          {tr("Cancel order")}
        </button>
      )}
    </article>
  );
}
