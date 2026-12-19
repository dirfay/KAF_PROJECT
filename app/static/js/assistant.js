(function () {
	"use strict";

	const ENDPOINT = "/ask-rag";
	const STORAGE_KEY = "kaf_assistant_chat_v2";
	const MAX_MESSAGES = 200;

	const btn = document.getElementById("kaf-assistant-btn");
	const panel = document.getElementById("kaf-assistant-panel");
	const out = document.getElementById("kaf-chat-output");
	const input = document.getElementById("kaf-chat-input");
	const send = document.getElementById("kaf-chat-send");

	if (!btn || !panel || !out || !input || !send) {
		console.warn("Assistant UI elements not found assistant.js not initialized.");
		return;
	}

	const CONFIG =
		(typeof window !== "undefined" && window.KAF_ASSISTANT_CONFIG) || {};

	const WELCOME_TITLE = CONFIG.welcome_title || "Вітаю! Я асистент кафедри.";
	const WELCOME_TEXT =
		CONFIG.welcome_text ||
		"Я можу допомогти з питаннями про вступ, освітні програми, контакти, графік прийому, стажування, наукову діяльність та новини кафедри.";
	const EXAMPLE_QUESTIONS =
		Array.isArray(CONFIG.example_questions) && CONFIG.example_questions.length
			? CONFIG.example_questions.slice(0, 6)
			: [
					"Як вступити?",
					"Де знаходиться кафедра?",
					"Які є освітні програми?",
					"Який email кафедри?",
					"Чи є стажування?",
					"Які останні новини?",
			  ];

	function escapeHtml(str) {
		if (str == null) return "";
		return String(str)
			.replaceAll("&", "&amp;")
			.replaceAll("<", "&lt;")
			.replaceAll(">", "&gt;")
			.replaceAll('"', "&quot;")
			.replaceAll("'", "&#39;");
	}

	function textToHtmlWithBreaks(text) {
		return escapeHtml(text).replace(/\n/g, "<br/>");
	}

	function saveHistory(arr) {
		try {
			sessionStorage.setItem(STORAGE_KEY, JSON.stringify(arr.slice(-MAX_MESSAGES)));
		} catch (e) {
			console.warn("Failed to save assistant history:", e);
		}
	}

	function loadHistory() {
		try {
			const raw = sessionStorage.getItem(STORAGE_KEY);
			return raw ? JSON.parse(raw) : [];
		} catch (e) {
			return [];
		}
	}

	function scrollToBottom() {
		out.scrollTop = out.scrollHeight;
	}

	// --- Метадані та джерела відповіді асистента ---

	function methodLabel(extras) {
		if (extras.fallback || extras.retrieval_method === "keyword_fallback") {
			return "Резервний ключовий пошук (генеративна модель недоступна)";
		}
		if (extras.retrieval_method === "hybrid_rrf") {
			return "Гібридний пошук: BM25 + семантичний (злиття RRF)";
		}
		return extras.retrieval_method || "";
	}

	function safeSourceUrl(url) {
		if (typeof url !== "string") return "";
		const value = url.trim();
		if (/^https?:\/\//i.test(value) || value.startsWith("/")) return value;
		return "";
	}

	function buildAnswerExtras(extras) {
		const wrap = document.createElement("div");
		wrap.className = "kaf-answer-extras";

		const metaParts = [];
		const method = methodLabel(extras);
		if (method) metaParts.push("Метод: " + escapeHtml(method));
		if (!extras.fallback && extras.model) {
			metaParts.push("Модель: " + escapeHtml(String(extras.model)));
		}
		if (typeof extras.latency === "number" && extras.latency > 0) {
			metaParts.push("час відповіді: " + extras.latency.toFixed(1) + " с");
		}
		if (metaParts.length) {
			const meta = document.createElement("div");
			meta.className = "kaf-answer-meta";
			meta.innerHTML = metaParts.join(" · ");
			wrap.appendChild(meta);
		}

		const sources = Array.isArray(extras.sources) ? extras.sources : [];
		if (sources.length) {
			const block = document.createElement("div");
			block.className = "kaf-sources";

			const title = document.createElement("div");
			title.className = "kaf-sources-title";
			title.textContent = "Джерела:";
			block.appendChild(title);

			const list = document.createElement("ol");
			sources.forEach((source) => {
				const item = document.createElement("li");
				const label = escapeHtml(
					(source && (source.title || source.source_id)) || "Джерело"
				);
				const url = safeSourceUrl(source && source.url);
				if (url) {
					item.innerHTML =
						'<a href="' +
						escapeHtml(url) +
						'" target="_blank" rel="noopener">' +
						label +
						"</a>";
				} else {
					item.innerHTML = label;
				}
				if (source && typeof source.score === "number") {
					const score = document.createElement("span");
					score.className = "kaf-source-score";
					score.textContent = "RRF " + source.score.toFixed(3);
					item.appendChild(score);
				}
				list.appendChild(item);
			});
			block.appendChild(list);
			wrap.appendChild(block);
		}

		return wrap;
	}

	function appendMessage(msg, role, extras) {
		const el = document.createElement("div");
		el.className = "kaf-msg " + (role === "user" ? "kaf-user" : "kaf-bot");
		el.setAttribute("data-role", role);
		el.innerHTML = textToHtmlWithBreaks(msg);

		if (role === "bot" && extras) {
			el.appendChild(buildAnswerExtras(extras));
		}

		if (role === "bot") {
			const tools = document.createElement("div");
			tools.style.marginTop = "6px";
			tools.style.display = "flex";
			tools.style.gap = "8px";
			tools.style.justifyContent = "flex-end";

			const copyBtn = document.createElement("button");
			copyBtn.type = "button";
			copyBtn.className = "btn";
			copyBtn.style.padding = "4px 8px";
			copyBtn.style.fontSize = "0.85rem";
			copyBtn.textContent = "Скопіювати";
			copyBtn.addEventListener("click", async () => {
				try {
					await navigator.clipboard.writeText(msg);
					copyBtn.textContent = "Скопійовано";
					setTimeout(() => (copyBtn.textContent = "Скопіювати"), 1200);
				} catch (e) {
					copyBtn.textContent = "Помилка";
					setTimeout(() => (copyBtn.textContent = "Скопіювати"), 1200);
				}
			});

			tools.appendChild(copyBtn);
			el.appendChild(tools);
		}

		out.appendChild(el);
		scrollToBottom();
	}

	function appendWelcomeBlock() {
		const wrap = document.createElement("div");
		wrap.className = "kaf-msg kaf-bot kaf-welcome";
		wrap.setAttribute("data-role", "bot");

		const title = document.createElement("div");
		title.style.fontWeight = "600";
		title.style.marginBottom = "6px";
		title.textContent = WELCOME_TITLE;

		const text = document.createElement("div");
		text.innerHTML = textToHtmlWithBreaks(WELCOME_TEXT);

		const hint = document.createElement("div");
		hint.style.marginTop = "10px";
		hint.style.marginBottom = "8px";
		hint.style.fontSize = "0.95rem";
		hint.style.color = "#444";
		hint.textContent = "Спробуйте одне з питань:";

		const actions = document.createElement("div");
		actions.className = "kaf-examples";

		EXAMPLE_QUESTIONS.forEach((question) => {
			const qBtn = document.createElement("button");
			qBtn.type = "button";
			qBtn.className = "btn";
			qBtn.textContent = question;
			qBtn.addEventListener("click", () => {
				askServer(question);
			});
			actions.appendChild(qBtn);
		});

		wrap.appendChild(title);
		wrap.appendChild(text);
		wrap.appendChild(hint);
		wrap.appendChild(actions);

		out.appendChild(wrap);
		scrollToBottom();
	}

	let history = loadHistory();
	if (history && history.length) {
		history.forEach(m => appendMessage(m.text, m.role, m.extras));
	}

	function showWelcomeIfNeeded() {
		if (!history.length && !out.children.length) {
			appendWelcomeBlock();
		}
	}

	function togglePanel(show) {
		const isHidden = panel.hasAttribute("hidden");
		const shouldShow = typeof show === "boolean" ? show : isHidden;
		if (shouldShow) {
			panel.removeAttribute("hidden");
			showWelcomeIfNeeded();
			input.focus();
		} else {
			panel.setAttribute("hidden", "");
		}
	}

	btn.addEventListener("click", () => {
		const isHidden = panel.hasAttribute("hidden");
		togglePanel(isHidden);
	});

	const closeBtn = document.getElementById("kaf-chat-close");
	if (closeBtn) {
		closeBtn.addEventListener("click", () => togglePanel(false));
	}

	document.addEventListener("keydown", (e) => {
		if (e.key === "Escape" && !panel.hasAttribute("hidden")) {
			togglePanel(false);
		}
	});

	/* --- Приховані команди (вхід в адмінку) ------------------------------ */
	function trySecretCommand(q) {
		const cmd = String(q || "").trim().toLowerCase();
		if (cmd === "admin" || cmd === "/admin") {
			window.location.href = "/admin";
			return true;
		}
		return false;
	}

	async function askServer(question) {
		if (!question || !question.trim()) return;

		const q = question.trim();

		history.push({ role: "user", text: q });
		saveHistory(history);
		appendMessage(q, "user");

		appendMessage("Зачекайте, шукаю відповідь…", "bot");

		send.disabled = true;
		input.disabled = true;

		try {
			const payload = {
				question: q,
				url: window.location.href,
				title: document.title || ""
			};

			const res = await fetch(ENDPOINT, {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				body: JSON.stringify(payload),
				credentials: "same-origin"
			});

			const botPlaceholders = Array.from(out.querySelectorAll(".kaf-msg.kaf-bot"));
			const lastPlaceholder = botPlaceholders[botPlaceholders.length - 1];
			if (lastPlaceholder && lastPlaceholder.textContent.includes("Зачекайте")) {
				lastPlaceholder.remove();
			}

			if (!res.ok) {
				let errText = `Помилка сервера ${res.status}`;
				try {
					const json = await res.json();
					errText += json.detail ? `: ${json.detail}` : "";
				} catch (e) {
					const t = await res.text();
					if (t) errText += `: ${t}`;
				}
				appendMessage(errText, "bot");
				history.push({ role: "bot", text: errText });
				saveHistory(history);
				return;
			}

			const json = await res.json();
			const answer = json.answer || "Відповідь не знайдена.";
			const extras = {
				fallback: !!json.fallback,
				retrieval_method: json.retrieval_method || "",
				model: json.model || "",
				latency: typeof json.latency === "number" ? json.latency : null,
				sources: Array.isArray(json.sources) ? json.sources : []
			};

			appendMessage(answer, "bot", extras);
			history.push({ role: "bot", text: answer, extras: extras });
			saveHistory(history);
		} catch (err) {
			const botPlaceholders2 = Array.from(out.querySelectorAll(".kaf-msg.kaf-bot"));
			const lastPlaceholder2 = botPlaceholders2[botPlaceholders2.length - 1];
			if (lastPlaceholder2 && lastPlaceholder2.textContent.includes("Зачекайте")) {
				lastPlaceholder2.remove();
			}

			const errMsg = "Помилка запиту: " + (err && err.message ? err.message : String(err));
			appendMessage(errMsg, "bot");
			history.push({ role: "bot", text: errMsg });
			saveHistory(history);
		} finally {
			send.disabled = false;
			input.disabled = false;
			input.value = "";
			input.focus();
		}
	}

	send.addEventListener("click", () => {
		const q = input.value.trim();
		if (!q) return;
		if (trySecretCommand(q)) return;
		askServer(q);
	});

	input.addEventListener("keydown", (e) => {
		if (e.key === "Enter" && !e.shiftKey) {
			e.preventDefault();
			send.click();
		}
	});

	function clearChat() {
		history = [];
		saveHistory(history);
		out.innerHTML = "";
		showWelcomeIfNeeded();
	}

	(function addClearButton() {
		const hdr = panel.querySelector("header");
		if (!hdr) return;
		const clear = document.createElement("button");
		clear.type = "button";
		clear.className = "btn";
		clear.textContent = "Очистити";
		clear.addEventListener("click", () => {
			if (!confirm("Видалити історію чату в поточній сесії?")) return;
			clearChat();
		});
		const actions = hdr.querySelector(".kaf-header-actions");
		if (actions) actions.insertBefore(clear, actions.firstChild);
		else hdr.appendChild(clear);
	})();

	if (!panel.hasAttribute("hidden")) {
		panel.setAttribute("hidden", "");
	}

	(function checkOpenParam() {
		try {
			const u = new URL(window.location.href);
			if (u.searchParams.get("assistant") === "1") {
				togglePanel(true);
			}
		} catch (e) { }
	})();

})();