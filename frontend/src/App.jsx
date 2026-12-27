import React, { useEffect, useState, useRef } from "react";
import {
  Sparkles,
  Search,
  MapPin,
  ChevronDown,
  ArrowUpRight,
  Leaf,
  SlidersHorizontal,
  ShoppingBag,
  Clock,
  Users,
  User,
  LogOut,
  X,
  Check,
  UtensilsCrossed,
  Heart,
  ArrowRight,
} from "lucide-react";
import {
  api,
  tool,
  token,
  saveToken,
  stream,
  money,
  tr,
  getLanguage,
  setLanguage,
  stopSpeech,
} from "./api.js";
import {
  FoodArt,
  FoodCard,
  RestaurantCard,
  Modal,
  CartPanel,
  Checkout,
  ChatPanel,
  OrderCard,
} from "./components.jsx";
const blankProfile = {
  name: "Food lover",
  city: "Bengaluru",
  diet: "veg",
  allergens: [],
  budget: 500,
  address: "",
  latitude: null,
  longitude: null,
};
export default function App() {
  const [signed, setSigned] = useState(!!token),
    [profile, setProfile] = useState(blankProfile),
    [page, updatePage] = useState("discover"),
    [dishes, setDishes] = useState([]),
    [restaurants, setRestaurants] = useState([]),
    [restaurant, setRestaurant] = useState(null),
    [total, setTotal] = useState(0),
    [cart, setCart] = useState(null),
    [orders, setOrders] = useState([]),
    [messages, setMessages] = useState([]),
    [busy, setBusy] = useState(false),
    [chatBusy, setChatBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [modal, setModal] = useState(null),
    [preview, setPreview] = useState(null),
    [filters, setFilters] = useState({
      query: "",
      sort: "recommended",
    }),
    [loading, setLoading] = useState(false),
    [group, setGroup] = useState(null),
    [system, setSystem] = useState(null),
    [mobileCart, setMobileCart] = useState(false),
    [replacement, setReplacement] = useState(null),
    [recommend, setRecommend] = useState("Your next favourite");
  const searchId = useRef(0);
  const chatAbort = useRef(null);
  const navigation = useRef([]);
  const [language, updateLanguage] = useState(getLanguage());
  function setPage(next) {
    if (next === "genie" && group) {
      setGroup(null);
      setNotice(
        "Genie uses your personal cart. Your shared cart is saved through its invitation link.",
      );
    }
    if (next !== page) {
      navigation.current.push(page);
      updatePage(next);
    }
  }
  function back() {
    setPreview(null);
    setModal(null);
    if (restaurant && (page === "discover" || page === "group")) {
      setRestaurant(null);
      setFilters((f) => ({...f, query: "", offset: 0}));
      return;
    }
    updatePage(navigation.current.pop() || "discover");
  }
  async function clearChat() {
    chatAbort.current?.abort();
    try {
      await api("history", undefined, "DELETE");
      setMessages([]);
      setPreview(null);
      setChatBusy(false);
    } catch (e) {
      showError(e);
    }
  }
  const showError = (e) => setError(e.message || String(e));
  useEffect(() => {
    function expired() {
      chatAbort.current?.abort();
      searchId.current++;
      setSigned(false);
      setProfile(blankProfile);
      setCart(null);
      setOrders([]);
      setMessages([]);
      setDishes([]);
      setRestaurants([]);
      setRestaurant(null);
      setGroup(null);
      setPreview(null);
      setChatBusy(false);
      setModal("auth");
      setError("Your session expired. Please sign in again.");
    }
    window.addEventListener("twiggy-session-expired", expired);
    return () => window.removeEventListener("twiggy-session-expired", expired);
  }, []);
  async function refresh() {
    if (!token) return;
    const [c, o] = await Promise.all([
      tool(
        "view_cart",
        group
          ? {
              group_id: group.id,
            }
          : {},
      ),
      api("orders"),
    ]);
    setCart(c);
    setOrders(Array.isArray(o) ? o : []);
  }
  async function discover() {
    const id = ++searchId.current;
    setLoading(true);
    try {
      const result = !token
        ? await api("browse?city=" + encodeURIComponent(profile.city) + (restaurant ? "&restaurant_id=" + encodeURIComponent(restaurant.id) : ""), filters)
        : restaurant
        ? await tool("get_menu", {restaurant_id: restaurant.id, limit: 24, offset: filters.offset || 0, filters})
        : await tool("search_restaurants", filters);
      if (id === searchId.current) {
        setDishes(result.dishes);
        setTotal(result.total);
        if (!restaurant) setRestaurants(result.restaurants || []);
      }
    } catch (e) {
      showError(e);
    } finally {
      if (id === searchId.current) setLoading(false);
    }
  }
  useEffect(() => {
    if (!signed) return;
    api("profile").then(setProfile).catch(showError);
    api("history")
      .then((m) => setMessages(Array.isArray(m) ? m : []))
      .catch(showError);
    api("system").then(setSystem).catch(showError);
    api("recommendations")
      .then((r) => setRecommend(r.label + " inspiration"))
      .catch(() => {});
    refresh().catch(showError);
    const invite = new URLSearchParams(location.search).get("group");
    if (invite)
      api("groups/join", {
        invite,
      })
        .then((r) => api("groups/" + r.id))
        .then((g) => {
          setGroup(g);
          setPage("group");
        })
        .catch(showError);
  }, [signed]);
  useEffect(() => {
    const timer = setTimeout(discover, 250);
    return () => clearTimeout(timer);
  }, [filters, signed, profile, restaurant]);
  useEffect(() => { setRestaurant(null); }, [profile.city, profile.diet, profile.allergens.join(",")]);
  useEffect(() => {
    if (!signed) return;
    const abort = new AbortController();
    async function listen() {
      while (!abort.signal.aborted) {
        try {
          await stream(
            "events" + (group ? "?group_id=" + group.id : ""),
            null,
            (e) => {
              if (e.cart && Array.isArray(e.cart.items)) setCart(e.cart);
              if (Array.isArray(e.orders)) setOrders(e.orders);
            },
            abort.signal,
          );
        } catch (e) {
          if (abort.signal.aborted) return;
        }
        await new Promise((r) => setTimeout(r, 2500));
      }
    }
    listen();
    return () => abort.abort();
  }, [signed, group?.id]);
  async function add(d) {
    if (!signed) {
      setModal("auth");
      return;
    }
    if (cart?.items?.length && cart.items[0].restaurant_id !== d.restaurant_id) {
      if (group) {
        showError(new Error("Your group orders from one restaurant. Return to your personal cart to start a separate order."));
        return;
      }
      setReplacement(d);
      return;
    }
    setBusy(true);
    setError("");
    try {
      let existing = cart?.items.find(
        (i) => i.id === d.id && i.user_id === profile.id,
      );
      await tool("add_to_cart", {
        dish_id: d.id,
        quantity: (existing?.quantity || 0) + 1,
        ...(group
          ? {
              group_id: group.id,
            }
          : {}),
        expected_version: cart?.version,
      });
      setPreview(null);
      await refresh();
      setNotice(d.name + " added to your bag");
      setTimeout(() => setNotice(""), 2500);
    } catch (e) {
      showError(e);
    } finally {
      setBusy(false);
    }
  }
  async function edit(d, q) {
    if (d.user_id !== profile.id) {
      showError(
        new Error("Only the person who added this item can change it."),
      );
      return;
    }
    setBusy(true);
    try {
      await tool("add_to_cart", {
        dish_id: d.id,
        quantity: q,
        expected_version: cart.version,
        ...(group
          ? {
              group_id: group.id,
            }
          : {}),
      });
      setPreview(null);
      await refresh();
    } catch (e) {
      showError(e);
    } finally {
      setBusy(false);
    }
  }
  async function review() {
    setBusy(true);
    try {
      setPreview(
        await tool(
          "preview_order",
          group
            ? {
                group_id: group.id,
              }
            : {},
        ),
      );
    } catch (e) {
      showError(e);
    } finally {
      setBusy(false);
    }
  }
  async function confirm(high) {
    setBusy(true);
    try {
      if (high)
        await tool("acknowledge_high_value", {
          confirmation_id: preview.confirmation_id,
        });
      await tool("place_order", {
        confirmation_id: preview.confirmation_id,
      });
      setPreview(null);
      setPage("orders");
      await refresh();
    } catch (e) {
      showError(e);
    } finally {
      setBusy(false);
    }
  }
  async function send(text) {
    if (chatBusy) return;
    if (!signed) {
      setModal("auth");
      return;
    }
    setChatBusy(true);
    const controller = new AbortController();
    chatAbort.current = controller;
    const messageId =
      globalThis.crypto?.randomUUID?.() ||
      String(Date.now()) + "-" + Math.random();
    setPage("genie");
    setMessages((m) => [
      ...m,
      {
        role: "user",
        content: text,
      },
      {
        id: messageId,
        role: "assistant",
        content: "",
        trace: [],
      },
    ]);
    let answer = "",
      trace = [];
    try {
      await stream(
        "chat",
        {
          message: text,
          language,
        },
        (event) => {
          if (event.type === "error") throw Error(event.text);
          if (event.type === "delta") answer += event.text;
          if (event.type === "tool") trace.push(event);
          if (event.type === "done") {
            answer =
              typeof event.reply === "string"
                ? event.reply
                : "Please try again.";
            if (Array.isArray(event.suggestions) && event.suggestions.length)
              setDishes(event.suggestions);
            if (event.preview) setPreview(event.preview);
            if (event.order) setNotice("Your order is placed.");
            if (event.provider_status) setSystem(s => ({...s, providers: event.provider_status}));
          }
          setMessages((m) =>
            m.map((item) =>
              item.id === messageId
                ? {
                    id: messageId,
                    role: "assistant",
                    content: answer || "Checking your preferences…",
                    trace: [...trace],
                    engine: event.engine,
                    tokens: event.tokens,
                    usage: event.usage,
                  }
                : item,
            ),
          );
        },
        controller.signal,
      );
      await refresh();
    } catch (e) {
      if (controller.signal.aborted) return;
      showError(e);
      setMessages((m) =>
        m.map((item) =>
          item.id === messageId
            ? {
                ...item,
                content: e.message,
              }
            : item,
        ),
      );
    } finally {
      setChatBusy(false);
    }
  }
  async function saveProfile(p) {
    setBusy(true);
    try {
      const saved = await api("profile", p, "PUT");
      setProfile(saved);
      if (saved.cart_warning) setNotice(saved.cart_warning);
      setModal(null);
      setPreview(null);
      setFilters({
        query: "",
        sort: "recommended",
      });
      await refresh();
    } catch (e) {
      showError(e);
    } finally {
      setBusy(false);
    }
  }
  async function createGroup(name) {
    try {
      let g = await api("groups", {
        name,
      });
      setGroup(await api("groups/" + g.id));
      setPage("group");
      setModal(null);
    } catch (e) {
      showError(e);
    }
  }
  const cartPanel = (
    <CartPanel
      cart={cart}
      onEdit={edit}
      onPreview={review}
      busy={busy}
      group={group}
      onShare={async (d, shared) => {
        try {
          await api("groups/" + group.id + "/share", {
            dish_id: d.id,
            shared,
          });
          await refresh();
        } catch (e) {
          showError(e);
        }
      }}
    />
  );
  return (
    <>
      <header className="topbar">
        <a className="logo" href="/">
          {tr("twiggy")}
          <span>✳</span>
        </a>
        <button
          className="location"
          onClick={() => (signed ? setModal("profile") : setModal("auth"))}
        >
          <MapPin size={17} />
          <span>
            <small>{tr("DELIVER TO")}</small>
            <strong>{profile.city}</strong>
          </span>
          <ChevronDown size={13} />
        </button>
        <nav>
          {[
            ["discover", "Discover"],
            ["genie", "Ask Genie"],
            ["orders", "My orders"],
            ["group", "Order together"],
          ].map(([key, label]) => (
            <button
              key={key}
              className={page === key ? "active" : ""}
              onClick={() => setPage(key)}
            >
              {key === "genie" && <Sparkles size={14} />} {tr(label)}
            </button>
          ))}
        </nav>
        <select
          aria-label={tr("Language / भाषा")}
          value={language}
          onChange={(e) => {
            setLanguage(e.target.value);
            updateLanguage(e.target.value);
          }}
        >
          <option value="en">{tr("English")}</option>
          <option value="hi">हिंदी</option>
        </select>
        <button
          className="profile-button"
          onClick={() => setModal(signed ? "profile" : "auth")}
        >
          <User size={16} />
          <span>{signed ? profile.name.split(" ")[0] : tr("Sign in")}</span>
        </button>
      </header>
      {signed && <div className="preference-strip" role="status">
        <span><Leaf size={14}/> {profile.diet}</span><span>{getLanguage() === "hi" ? "एलर्जी" : "Allergies"}: {profile.allergens.join(", ") || (getLanguage() === "hi" ? "कोई दर्ज नहीं" : "none recorded")}</span>
        <span>{money(profile.budget * 100)}</span>
        {system && <span>{system.database || "Database"} · Groq → Cloudflare Workers AI</span>}
        {!group && cart && <button className="secondary" disabled={chatBusy || busy} onClick={() => setModal("resetPreferences")}>{tr("Reset order preferences")}</button>}
      </div>}
      <main className="main">
        {page !== "discover" && (
          <button className="secondary back-button" onClick={back}>
            ← {tr("Back")}
          </button>
        )}
        <div className="eyebrow-row">
          <span>
            <span className="live-dot" />
            {tr("YOUR CITY. YOUR KIND OF FOOD.")}
          </span>
          <span>{tr("Demo kitchens · simulated orders")}</span>
        </div>
        {error && (
          <div className="alert" role="alert">
            <span>{error}</span>
            <button
              className="icon"
              onClick={() => setError("")}
              aria-label={tr("Dismiss error")}
            >
              <X size={17} />
            </button>
          </div>
        )}
        {notice && (
          <div className="toast" role="status">
            <Check size={16} />
            {notice}
          </div>
        )}
        {page === "discover" && !restaurant && (
          <>
            <section className="hero">
              <div className="hero-copy">
                <span className="pill">
                  <Leaf size={13} />
                  {tr("GOOD FOOD. GOOD MOOD.")}
                </span>
                <h1>
                  {tr("A little craving.")}
                  <br />
                  <em>{tr("A lovely meal.")}</em>
                </h1>
                <p>
                  {tr(
                    "Fresh finds, familiar favourites, and food that fits you.",
                  )}
                  <br className="desktop" />
                  {tr("Let’s make your next meal a good one.")}
                </p>
                <button className="primary" onClick={() => setPage("genie")}>
                  <Sparkles size={16} />
                  {tr("Find my meal with Genie")} <ArrowUpRight size={18} />
                </button>
                <div className="hero-notes">
                  <span>
                    <Check size={13} />
                    {tr("Your diet, respected")}
                  </span>
                  <span>
                    <Check size={13} />
                    {tr("Your budget, considered")}
                  </span>
                </div>
              </div>
              <div className="hero-art">
                <div className="hero-circle" />
                <FoodArt kind={2} large />
                <div className="floating-note">
                  <span className="leaf-dot">
                    <Leaf size={16} />
                  </span>
                  <div>
                    <strong>{tr("Made for your kind of day")}</strong>
                    <small>{tr("A thoughtful choice, every time.")}</small>
                  </div>
                </div>
              </div>
            </section>
            <section className="quick-picks">
              <div>
                <h2>{tr("What are you in the mood for?")}</h2>
                <p>{tr("A good place to start.")}</p>
              </div>
              <div className="cuisines">
                {["All", ...(system?.catalogue?.cuisines || ["South Indian", "North Indian", "Chinese", "Biryani", "Street Food", "Desserts"])].map((c, index) => [c, ["✳", "◉", "✦", "≋", "❋", "◭"][index % 6]]).map(([c, icon]) => (
                  <button
                    className={
                      (filters.cuisine || "All") === c ? "selected" : ""
                    }
                    key={c}
                    onClick={() =>
                      setFilters((f) => ({
                        ...f,
                        cuisine: c === "All" ? "" : c,
                      }))
                    }
                  >
                    <span>{icon}</span>
                    {tr(c)}
                  </button>
                ))}
              </div>
            </section>
          </>
        )}
        {page === "genie" && (
          <div className="page-heading">
            <span className="kicker">{tr("YOUR LOCAL FOOD COMPANION")}</span>
            <h1>{tr("A good meal is a conversation away.")}</h1>
            <p>
              {tr(
                "Tell Genie what matters. Your preferences are checked in code before checkout.",
              )}
            </p>
          </div>
        )}
        {page === "orders" && (
          <>
            <div className="page-heading">
              <span className="kicker">{tr("FROM THE KITCHEN TO YOU")}</span>
              <h1>{tr("Your orders")}</h1>
              <p>{tr("Live updates, all in one place.")}</p>
            </div>
            {orders.length ? (
              orders.map((o) => (
                <OrderCard
                  key={o.id}
                  order={o}
                  onCancel={async (id) => {
                    try {
                      await tool("cancel_order", {
                        order_id: id,
                      });
                      await refresh();
                    } catch (e) {
                      showError(e);
                    }
                  }}
                />
              ))
            ) : (
              <div className="empty-state">
                <ShoppingBag size={40} />
                <h2>{tr("Your next good meal starts here.")}</h2>
                <p>
                  {tr("No orders yet. Browse a few favourites to get started.")}
                </p>
                <button className="primary" onClick={() => setPage("discover")}>
                  {tr("Explore food")}
                  <ArrowRight size={16} />
                </button>
              </div>
            )}
          </>
        )}
        {page === "group" && (
          <section className="group-header">
            <div>
              <span className="kicker">
                {tr("GOOD FOOD IS BETTER TOGETHER")}
              </span>
              <h1>{group?.name || "Bring everyone to the table."}</h1>
              <p>
                {group
                  ? "Everyone adds their favourites. The host reviews and confirms."
                  : "Share one cart. Keep everyone’s preferences in mind."}
              </p>
            </div>
            {!group ? (
              <button
                className="primary"
                onClick={() => setModal(signed ? "group" : "auth")}
              >
                <Users size={17} />
                {tr("Start a group order")}
              </button>
            ) : (
              <div className="group-actions">
                <span>
                  {group.members.length}
                  {tr("people ·")}{" "}
                  {group.is_owner ? "You are the host" : "Member"}
                </span>
                {group.invite && (
                  <button
                    className="secondary"
                    onClick={() => {
                      navigator.clipboard
                        .writeText(location.origin + "/?group=" + group.invite)
                        .then(() => setNotice("Invite link copied"))
                        .catch(showError);
                    }}
                  >
                    {tr("Copy invitation link")}
                  </button>
                )}
                <button
                  className="secondary"
                  onClick={() => {
                    setGroup(null);
                    setPage("discover");
                  }}
                >
                  {tr("Back to personal cart")}
                </button>
              </div>
            )}
          </section>
        )}
        {page !== "orders" && (
          <div
            className={
              "content-layout " + (page === "genie" ? "chat-layout" : "")
            }
          >
            <div className="content-main">
              {page === "genie" ? (
                <>
                  <ChatPanel
                    orders={orders}
                    messages={messages}
                    onSend={send}
                    busy={chatBusy}
                    onError={showError}
                    onClear={clearChat}
                  />
                  {dishes.length > 0 && (
                    <div className="suggestions">
                      <h2>{tr("A few things you might love")}</h2>
                      <div className="food-grid">
                        {dishes.slice(0, 3).map((d, i) => (
                          <FoodCard
                            key={d.id}
                            dish={d}
                            index={i}
                            onAdd={add}
                            disabled={busy}
                          />
                        ))}
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <>
                  {restaurant && <section className="restaurant-banner">
                    <button className="secondary" onClick={() => {setRestaurant(null); setFilters(f => ({...f, query: "", offset: 0}));}}>{tr("← All restaurants")}</button>
                    <div className="restaurant-details"><span>★ {restaurant.rating} · {restaurant.cuisine}</span><span>{restaurant.distance_km} km · {restaurant.min_eta}–{restaurant.max_eta} {tr("min")}</span><span>{tr("Delivery")} {money(restaurant.delivery_fee_paise)} · {restaurant.open_hours}</span></div>
                    <p>{tr("Menu filtered for your diet, allergies and budget. One restaurant per order.")}</p>
                  </section>}
                  <div className="discovery-heading">
                    <div>
                      <span className="kicker">
                        {tr("PICKED WITH YOUR PREFERENCES IN MIND")}
                      </span>
                      <h2>{restaurant ? restaurant.name : tr("Restaurants near you")}</h2>
                      <p>
                        {signed
                          ? restaurant ? total + " matching menu items · " + restaurant.cuisine : restaurants.length + " restaurants · " + profile.city
                          : "Sign in to discover restaurants matching your preferences."}
                      </p>
                    </div>
                    <label className="search">
                      <Search size={17} />
                      <input
                        aria-label={tr(restaurant ? "Search menu" : "Search restaurants")}
                        placeholder={tr(restaurant ? "Find a dish in this menu…" : "Restaurant, cuisine or dish…")}
                        value={filters.query}
                        onChange={(e) =>
                          setFilters((f) => ({
                            ...f,
                            query: e.target.value,
                            offset: 0,
                          }))
                        }
                      />
                    </label>
                  </div>
                  <div className="filter-bar">
                    <button
                      className="filter-chip"
                      onClick={() => setModal("filters")}
                    >
                      <SlidersHorizontal size={14} />
                      {tr("Filters")}
                    </button>
                    <button
                      className={
                        "filter-chip " + (filters.max_eta ? "chosen" : "")
                      }
                      onClick={() =>
                        setFilters((f) => ({
                          ...f,
                          max_eta: f.max_eta ? undefined : 30,
                        }))
                      }
                    >
                      <Clock size={14} />
                      {tr("Under 30 min")}
                    </button>
                    <button
                      className={
                        "filter-chip " + (filters.max_price ? "chosen" : "")
                      }
                      onClick={() =>
                        setFilters((f) => ({
                          ...f,
                          max_price: f.max_price ? undefined : 300,
                        }))
                      }
                    >
                      {tr("Under ₹300")}
                    </button>
                    <select
                      aria-label={tr("Sort dishes")}
                      value={filters.sort}
                      onChange={(e) =>
                        setFilters((f) => ({
                          ...f,
                          sort: e.target.value,
                        }))
                      }
                    >
                      <option value="recommended">{tr("Recommended")}</option>
                      <option value="price">{tr("Lowest total")}</option>
                      <option value="eta">{tr("Fastest arrival")}</option>
                      <option value="rating">{tr("Top rated")}</option>
                    </select>
                  </div>
                  {!signed && <div className="guest-notice"><p>{tr("Guest browsing: vegetarian options in Bengaluru, budget ₹500. Sign in to apply your own allergies and city.")}</p><button className="secondary" onClick={() => setModal("auth")}>{tr("Get started")}</button></div>}
                  {loading ? (
                    <div className="food-grid">{[1,2,3].map(i => <div className="skeleton" key={i}/>)}</div>
                  ) : (restaurant ? dishes.length : restaurants.length) ? (
                    <>
                      <div className="food-grid">
                        {restaurant ? dishes.map((d, i) => (
                          <FoodCard dish={d} index={i} key={d.id} onAdd={add} disabled={busy} />
                        )) : restaurants.map((r, i) => (
                          <RestaurantCard restaurant={r} index={i} key={r.id} onOpen={() => {
                            setRestaurant(r); setDishes([]); setLoading(true);
                            setFilters(f => ({...f, query: "", offset: 0}));
                          }} />
                        ))}
                      </div>
                      {restaurant && total > dishes.length && (
                        <div className="pagination">
                          <button
                            disabled={!filters.offset}
                            onClick={() =>
                              setFilters((f) => ({
                                ...f,
                                offset: Math.max(0, (f.offset || 0) - 24),
                              }))
                            }
                          >
                            {tr("Previous")}
                          </button>
                          <span>
                            {(filters.offset || 0) + 1}–
                            {Math.min(total, (filters.offset || 0) + 24)}
                            {tr("of")} {total}
                          </span>
                          <button
                            disabled={(filters.offset || 0) + 24 >= total}
                            onClick={() =>
                              setFilters((f) => ({
                                ...f,
                                offset: (f.offset || 0) + 24,
                              }))
                            }
                          >
                            {tr("Next")}
                          </button>
                        </div>
                      )}
                    </>
                  ) : (
                    <div className="empty-state">
                      <Search size={32} />
                      <h2>{tr("No exact matches this time.")}</h2>
                      <p>
                        {tr(
                          "Try a different cuisine or adjust your budget and ETA. Your dietary restrictions stay protected.",
                        )}
                      </p>
                      <button
                        className="secondary"
                        onClick={() =>
                          setFilters({
                            query: "",
                            sort: "recommended",
                          })
                        }
                      >
                        {tr("Reset search filters")}
                      </button>
                    </div>
                  )}
                </>
              )}
            </div>
            <aside className="sidebar">
              {cartPanel}
              {page !== "genie" && (
                <section className="genie-teaser">
                  <div className="genie-icon">
                    <Sparkles size={22} />
                  </div>
                  <h3>
                    {tr("Can’t decide?")}
                    <br />
                    {tr("That’s what Genie is for.")}
                  </h3>
                  <p>
                    {tr("“Something spicy, vegetarian,")}
                    <br />
                    {tr("and under ₹300.”")}
                  </p>
                  <button onClick={() => setPage("genie")}>
                    {tr("Let’s find your meal")}
                    <ArrowUpRight size={17} />
                  </button>
                </section>
              )}
              <div className="safety-note">
                <ShieldIcon />
                <p>
                  {tr(
                    "Allergen information comes from the catalogue. Kitchen cross-contact is not independently verified.",
                  )}
                </p>
              </div>
            </aside>
          </div>
        )}
        <footer>
          <a className="logo" href="/">
            {tr("twiggy")}
            <span>✳</span>
          </a>
          <p>{tr("Good food. Thoughtful technology.")}</p>
          <span>{tr("Built around your preferences.")}</span>
        </footer>
      </main>
      <button className="mobile-cart" onClick={() => setMobileCart(true)}>
        <ShoppingBag size={18} />
        {cart?.items?.length || 0}
        {tr("items")} <strong>{money(cart?.total_paise)}</strong>
        <ArrowUpRight size={17} />
      </button>
      {mobileCart && (
        <Modal title={tr("Your food bag")} onClose={() => setMobileCart(false)}>
          {cartPanel}
        </Modal>
      )}
      {preview && (
        <Checkout
          preview={preview}
          onClose={() => { setPreview(null); setMobileCart(true); }}
          onAddress={() => { setPreview(null); setModal("profile"); }}
          onRefresh={review}
          onConfirm={confirm}
          busy={busy}
        />
      )}
      {replacement && <Modal title={tr("Start new cart")} onClose={() => setReplacement(null)}>
        <p>{getLanguage() === "hi" ? "दूसरा रेस्टोरेंट चुनने पर पुराने कार्ट का खाना हटेगा। क्या नया कार्ट शुरू करें?" : "This dish is from another restaurant. Starting a new cart replaces your current items. Your dietary restrictions stay protected."}</p>
        <button className="secondary" onClick={() => setReplacement(null)}>{tr("Keep current cart")}</button>
        <button className="primary" disabled={busy} onClick={async () => {
          setBusy(true);
          try { const next = await tool("start_new_cart", {dish_id: replacement.id, expected_version: cart.version}); setCart(next); setPreview(null); setReplacement(null); }
          catch(e) { showError(e); } finally { setBusy(false); }
        }}>{tr("Start new cart")}</button>
      </Modal>}
      {modal === "resetPreferences" && <Modal title={tr("Reset order preferences")} onClose={() => setModal(null)}>
        <p>{getLanguage() === "hi" ? "चैट में बताई पसंद रीसेट होगी। प्रोफ़ाइल की एलर्जी और आहार की शर्तें बनी रहेंगी। कार्ट का सामान रहेगा।" : "Reset the extra budget, time, spice and dietary preferences from this conversation? Profile allergies and diet remain enforced. Cart items stay."}</p>
        <button className="primary" disabled={busy} onClick={async () => { setBusy(true); try { setCart(await tool("reset_order_preferences", {expected_version: cart.version})); setPreview(null); setFilters({query: "", sort: "recommended"}); setModal(null); } catch(e) { showError(e); } finally { setBusy(false); } }}>{tr("Reset preferences")}</button>
      </Modal>}
      {modal === "auth" && (
        <Auth
          onClose={() => setModal(null)}
          onSuccess={async (r) => {
            saveToken(r.token);
            try {
              // Load the authenticated profile before showing its editable
              // form; a late profile fetch must not erase a new user's input.
              setProfile(await api("profile"));
            } catch (error) {
              saveToken("");
              throw error;
            }
            setSigned(true);
            setModal("profile");
          }}
        />
      )}
      {modal === "profile" && (
        <ProfileForm
          profile={profile}
          system={system}
          busy={busy}
          onSave={saveProfile}
          onClose={() => setModal(null)}
          onLogout={async () => {
            chatAbort.current?.abort();
            searchId.current++;
            await api("logout", {}).catch(() => {});
            setProfile(blankProfile);
            setPreview(null);
            setRestaurant(null);
            setRestaurants([]);
            setChatBusy(false);
            stopSpeech();
            saveToken("");
            setSigned(false);
            setModal(null);
            setCart(null);
            setDishes([]);
            setOrders([]);
            setMessages([]);
            setGroup(null);
          }}
          onForget={clearChat}
        />
      )}
      {modal === "filters" && (
        <FilterForm
          filters={filters}
          onSave={(f) => {
            setFilters({
              ...filters,
              ...f,
            });
            setModal(null);
          }}
          onClose={() => setModal(null)}
        />
      )}
      {modal === "group" && (
        <GroupForm onSave={createGroup} onClose={() => setModal(null)} />
      )}
    </>
  );
}
function ShieldIcon() {
  return <Leaf size={18} />;
}
function Auth({ onClose, onSuccess }) {
  const [mode, setMode] = useState("signup"),
    [email, setEmail] = useState(""),
    [password, setPassword] = useState(""),
    [name, setName] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  return (
    <Modal
      title={
        mode === "signup" ? "Your next good meal starts here." : "Welcome back."
      }
      onClose={onClose}
    >
      <p className="muted">
        {tr("A little about you helps us find a lot to love.")}
      </p>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          try {
            await onSuccess(
              await api(mode, {
                email,
                password,
                ...(mode === "signup"
                  ? {
                      name: name || "Food lover",
                    }
                  : {}),
              }),
            );
          } catch (e) {
            setError(e.message);
          } finally {
            setBusy(false);
          }
        }}
      >
        {mode === "signup" && (
          <label>
            {tr("Your name")}
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={80}
            />
          </label>
        )}
        <label>
          {tr("Email")}
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
        <label>
          {tr("Password")}
          <input
            type="password"
            aria-label={tr("Password")}
            aria-describedby="password-hint"
            required
            minLength={10}
            maxLength={128}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <small id="password-hint">{tr("At least 10 characters")}</small>
        </label>
        {error && <p className="form-error">{error}</p>}
        <button className="primary wide" disabled={busy}>
          {mode === "signup" ? "Create account" : "Sign in"}
          <ArrowUpRight size={17} />
        </button>
        <button
          type="button"
          className="text-button"
          onClick={() => setMode(mode === "signup" ? "login" : "signup")}
        >
          {mode === "signup"
            ? "Already have an account? Sign in"
            : "New here? Create an account"}
        </button>
      </form>
    </Modal>
  );
}
function ProfileForm({
  profile,
  system,
  onClose,
  onSave,
  onLogout,
  onForget,
  busy,
}) {
  const { id, cart_warning, ...initial } = profile;
  const [p, setP] = useState(initial);
  const [locationError, setLocationError] = useState("");
  useEffect(() => setP(initial), [profile.id]);
  const update = (k, v) =>
    setP((p) => ({
      ...p,
      [k]: v,
    }));
  return (
    <Modal title={tr("Make it yours")} onClose={onClose}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSave(p);
        }}
      >
        <label>
          {tr("Name")}
          <input
            value={p.name}
            onChange={(e) => update("name", e.target.value)}
          />
        </label>
        <div className="form-grid">
          <label>
            {tr("City")}
            <select
              value={p.city}
              onChange={(e) => update("city", e.target.value)}
            >
              {[
                "Pune",
                "Bengaluru",
                "Mumbai",
                "Delhi",
                "Hyderabad",
                "Chennai",
              ].map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label>
            {tr("Diet")}
            <select
              aria-label={tr("Diet")}
              required
              value={["veg", "jain", "eggetarian", "nonveg"].includes(p.diet) ? p.diet : ""}
              onChange={(e) => update("diet", e.target.value)}
            >
              <option value="" disabled>{tr("Select a supported diet")}</option>
              <option value="veg">{tr("Vegetarian")}</option>
              <option value="jain">{tr("Jain")}</option>
              <option value="eggetarian">{tr("Eggetarian")}</option>
              <option value="nonveg">{tr("Non-vegetarian")}</option>
            </select>
          </label>
        </div>
        <label>
          {tr("Allergens (comma separated)")}
          <input
            value={p.allergens.join(", ")}
            onChange={(e) =>
              update(
                "allergens",
                e.target.value.split(",").map((s) => s.trim()),
              )
            }
            placeholder={tr("peanuts, milk, soy")}
          />
        </label>
        <label>
          {tr("Default total budget ₹")}
          <input
            type="number"
            min="1"
            max="100000"
            required
            value={p.budget}
            onChange={(e) => update("budget", Number(e.target.value))}
          />
        </label>
        <label>
          {tr("Delivery address")}
          <textarea
            value={p.address}
            onChange={(e) => update("address", e.target.value)}
            placeholder={tr("House, street, locality")}
            required
          />
        </label>
        <details>
          <summary>{tr("Precise location (optional)")}</summary>
          <p className="muted">
            {tr("Without coordinates, ETA uses the city centre.")}
          </p>
          <button type="button" className="secondary" onClick={() => {
            setLocationError("");
            if (!navigator.geolocation) { setLocationError("Location is unavailable. Enter coordinates or use the city-centre estimate."); return; }
            navigator.geolocation.getCurrentPosition(position => setP(old => ({...old, latitude: position.coords.latitude, longitude: position.coords.longitude})), () => setLocationError("Location permission was unavailable. You can enter coordinates manually."), {timeout:10000});
          }}>{getLanguage() === "hi" ? "मेरा स्थान इस्तेमाल करें" : "Use my location"}</button>
          {locationError && <p role="alert">{locationError}</p>}
          <div className="form-grid">
            {["latitude", "longitude"].map((k) => (
              <label key={k}>
                {k}
                <input
                  type="number"
                  step="any"
                  value={p[k] ?? ""}
                  onChange={(e) =>
                    update(
                      k,
                      e.target.value === "" ? null : Number(e.target.value),
                    )
                  }
                />
              </label>
            ))}
          </div>
        </details>
        <p className="muted tiny">
          {tr(
            "Items stay in your cart. Changed preferences are checked again before ordering.",
          )}
        </p>
        <button className="primary wide" disabled={busy}>
          {tr("Save preferences")}
          <Check size={17} />
        </button>
      </form>
      <details className="system-info">
        <summary>{tr("Server status")}</summary>
        <p>
          {tr("AI:")}
          {system?.agent_mode === "rules" ? "Test workflow" : "Groq with Cloudflare Workers AI fallback"}
          <br />
          {tr("Model:")}
          {system?.model}
          <br />
          {tr("Catalogue:")}
          {system?.catalogue?.source || "demo"}
        </p>
      </details>
      {system?.providers && <div className="provider-status">{Object.entries(system.providers).map(([name, status]) => <p key={name}>
        <strong>{name === "groq" ? "Groq" : "Cloudflare Workers AI"}</strong>: {status.configured ? (status.last_error || "configured; live access checked on use") : "credentials missing"}
        {status.retry_in_seconds > 0 && <span> · retry eligible in about {status.retry_in_seconds}s after last status update</span>}
        <small> {status.model}</small>
      </p>)}</div>}
      <div className="profile-actions">
        <button onClick={onForget}>{tr("Clear chat memory")}</button>
        <button onClick={onLogout}>
          <LogOut size={14} />
          {tr("Sign out")}
        </button>
      </div>
    </Modal>
  );
}
function FilterForm({ filters, onSave, onClose }) {
  const [f, setF] = useState(filters);
  return (
    <Modal title={tr("Find your kind of meal")} onClose={onClose}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSave(f);
        }}
      >
        {[
          ["max_price", "Maximum total ₹", 1, 100000],
          ["max_eta", "Maximum ETA (minutes)", 1, 240],
          ["min_rating", "Minimum rating", 0, 5],
          ["max_spice", "Maximum spice level", 0, 5],
        ].map(([key, label, min, max]) => (
          <label key={key}>
            {label}
            <input
              type="number"
              min={min}
              max={max}
              step={key === "min_rating" ? ".1" : "1"}
              value={f[key] ?? ""}
              onChange={(e) =>
                setF({
                  ...f,
                  [key]: e.target.value ? Number(e.target.value) : undefined,
                })
              }
            />
          </label>
        ))}
        <button className="primary wide">{tr("Apply filters")}</button>
      </form>
    </Modal>
  );
}
function GroupForm({ onSave, onClose }) {
  const [name, setName] = useState("Lunch with friends");
  return (
    <Modal title={tr("Start a shared table")} onClose={onClose}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSave(name);
        }}
      >
        <label>
          {tr("Group name")}
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={80}
            required
          />
        </label>
        <p className="muted">
          {tr(
            "Friends sign in through your invitation link. Only you can confirm the order.",
          )}
        </p>
        <button className="primary wide">
          {tr("Create group")}
          <Users size={17} />
        </button>
      </form>
    </Modal>
  );
}
