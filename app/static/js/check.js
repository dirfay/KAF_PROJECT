(function () {
	"use strict";

	/* --- Стан елементів перевірки -------------------------------------- */
	function setStatus(item, state, text) {
		const badge = item.querySelector("[data-status]");
		if (!badge) return;
		badge.dataset.state = state;
		badge.textContent = text;
	}

	function resetItems() {
		document.querySelectorAll(".check-item").forEach((item) => {
			setStatus(item, "pending", "…");
		});
		const score = document.getElementById("check-score-number");
		const label = document.getElementById("check-score-label");
		if (score) score.textContent = "…";
		if (label) label.textContent = "перевіряється…";
	}

	function finishScore(passed, total) {
		const score = document.getElementById("check-score-number");
		const label = document.getElementById("check-score-label");
		if (!score || !label) return;
		score.textContent = passed + "/" + total;
		score.dataset.state = passed === total ? "ok" : "warn";
		label.textContent = passed === total
			? "усі перевірки пройдено"
			: "є зауваження — див. позначки";
	}

	/* --- Перевірка сторінок -------------------------------------------- */
	async function checkPages() {
		const items = Array.from(document.querySelectorAll("#check-pages .check-item"));
		let passed = 0;

		for (const item of items) {
			const url = item.dataset.url;
			try {
				const response = await fetch(url, { headers: { Accept: "text/html" } });
				if (response.ok) {
					setStatus(item, "ok", "ok");
					passed += 1;
				} else {
					setStatus(item, "fail", "помилка " + response.status);
				}
			} catch (error) {
				setStatus(item, "fail", "немає зв'язку");
			}
		}

		return { passed, total: items.length };
	}

	/* --- Перевірка стану системи --------------------------------------- */
	async function checkSystem() {
		const list = document.getElementById("check-system");
		if (!list) return { passed: 0, total: 0 };

		const items = Array.from(list.querySelectorAll(".check-item"));
		let passed = 0;
		let health = null;

		try {
			const response = await fetch("/health");
			health = await response.json();
		} catch (error) {
			health = null;
		}

		const checks = health && health.checks ? health.checks : {};

		for (const item of items) {
			const key = item.dataset.healthKey;
			let ok = false;
			let text = "ok";

			if (!health || health.ready !== true) {
				text = "система не готова";
			} else if (key && checks[key]) {
				ok = checks[key].ok === true;
				if (key === "ollama" && checks[key].reachable === true) {
					ok = true;
				}
				if (!ok) text = "недоступно";
			} else if (!key) {
				ok = checks.data ? checks.data.ok === true : false;
				if (!ok) text = "недоступно";
			}

			if (key === "ollama" && checks.ollama && checks.ollama.reachable === false) {
				ok = false;
				text = "LLM вимкнено (асистент працює у спрощеному режимі)";
			}

			setStatus(item, ok ? "ok" : "warn", text);
			if (ok) passed += 1;
		}

		const note = document.getElementById("check-system-note");
		if (note && health) {
			const sections = checks.data && checks.data.sections ? checks.data.sections : "?";
			note.textContent = "Розділів контенту: " + sections +
				". Статус: " + (health.status === "ready" ? "система готова до роботи" : health.status) + ".";
		}

		return { passed, total: items.length };
	}

	/* --- Загальна перевірка -------------------------------------------- */
	async function runAll() {
		const button = document.getElementById("check-run");
		if (button) button.disabled = true;

		resetItems();

		const pages = await checkPages();
		const system = await checkSystem();

		finishScore(pages.passed + system.passed, pages.total + system.total);

		if (button) button.disabled = false;
	}

	const runButton = document.getElementById("check-run");
	if (runButton) runButton.addEventListener("click", runAll);

	/* --- Питання до асистента ------------------------------------------ */
	function renderAnswer(container, text, state) {
		container.innerHTML = "";
		const paragraph = document.createElement("p");
		paragraph.className = "check-ask-text";
		paragraph.dataset.state = state || "ok";
		paragraph.textContent = text;
		container.appendChild(paragraph);
	}

	async function askAssistant(question) {
		const container = document.getElementById("check-ask-answer");
		if (!container || !question) return;

		renderAnswer(container, "Асистент шукає відповідь…", "pending");

		try {
			let data = null;
			try {
				const rag = await fetch("/ask-rag", {
					method: "POST",
					headers: { "Content-Type": "application/json" },
					body: JSON.stringify({ question: question })
				});
				if (rag.ok) data = await rag.json();
			} catch (error) {
				data = null;
			}

			if (!data || data.success !== true) {
				const response = await fetch("/ask", {
					method: "POST",
					headers: { "Content-Type": "application/json" },
					body: JSON.stringify({ question: question })
				});
				data = await response.json();
			}

			if (data.answer && data.success !== false && data.status !== "validation") {
				renderAnswer(container, data.answer, data.fallback || data.status === "not_found" ? "warn" : "ok");
			} else if (data.answer) {
				renderAnswer(container, data.answer, "warn");
			} else {
				renderAnswer(container, "На жаль, відповіді не знайдено. Спробуйте інше питання.", "warn");
			}
		} catch (error) {
			renderAnswer(container, "Не вдалося зв'язатися з асистентом. Спробуйте ще раз.", "fail");
		}
	}

	const askForm = document.getElementById("check-ask-form");
	if (askForm) {
		askForm.addEventListener("submit", function (event) {
			event.preventDefault();
			const input = document.getElementById("check-ask-input");
			askAssistant(input ? input.value.trim() : "");
		});
	}

	document.querySelectorAll(".check-chip").forEach((chip) => {
		chip.addEventListener("click", function () {
			const question = chip.dataset.question || chip.textContent.trim();
			const input = document.getElementById("check-ask-input");
			if (input) input.value = question;
			askAssistant(question);
		});
	});
})();
