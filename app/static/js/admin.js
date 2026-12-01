(function () {
	"use strict";

	/* --- Вкладки розділів ------------------------------------------------ */
	const tabs = Array.from(document.querySelectorAll(".admin-tab"));
	const panels = Array.from(document.querySelectorAll(".admin-view"));

	function activate(key) {
		tabs.forEach((tab) => {
			const on = tab.dataset.tab === key;
			tab.classList.toggle("is-active", on);
			tab.setAttribute("aria-selected", String(on));
		});
		panels.forEach((panel) => {
			panel.classList.toggle("is-active", panel.dataset.panel === key);
		});
		document
			.querySelectorAll('input[name="active"]')
			.forEach((input) => (input.value = key));
	}

	tabs.forEach((tab) =>
		tab.addEventListener("click", () => activate(tab.dataset.tab))
	);

	/* --- Записи списків (додавання / видалення) -------------------------- */
	document.querySelectorAll("[data-records-add]").forEach((button) => {
		button.addEventListener("click", () => {
			const wrap = button.closest("[data-records]");
			if (!wrap) return;
			const template = wrap.querySelector("[data-record-template]");
			const body = wrap.querySelector("[data-records-body]");
			if (!template || !body) return;

			const row = template.cloneNode(true);
			row.hidden = false;
			row.removeAttribute("data-record-template");
			row.classList.remove("admin-record-template");
			body.appendChild(row);

			const first = row.querySelector("input, textarea");
			if (first) first.focus();
		});
	});

	document.addEventListener("click", (event) => {
		const remove =
			event.target && event.target.closest
				? event.target.closest(".admin-record-remove")
				: null;
		if (!remove) return;
		const row = remove.closest(".admin-record-row");
		if (row) row.remove();
	});

	/* --- Серіалізація форм у JSON --------------------------------------- */
	function lines(text) {
		return (text || "")
			.split("\n")
			.map((line) => line.trim())
			.filter(Boolean);
	}

	function collectRows(wrap) {
		const rows = [];
		const body = wrap.querySelector("[data-records-body]");
		if (!body) return rows;

		Array.from(body.children).forEach((row) => {
			if (!row.classList.contains("admin-record-row")) return;
			const record = {};
			row.querySelectorAll("[data-sub]").forEach((el) => {
				record[el.dataset.sub] =
					el.dataset.subkind === "list" ? lines(el.value) : el.value;
			});
			rows.push(record);
		});

		return rows;
	}

	document.querySelectorAll("[data-section-form]").forEach((form) => {
		form.addEventListener("submit", () => {
			const type = form.dataset.type;
			let data;

			if (type === "text") {
				const scalar = form.querySelector("[data-scalar]");
				data = scalar ? scalar.value : "";
			} else if (type === "records") {
				const wrap = form.querySelector('[data-records="__main__"]');
				data = wrap ? collectRows(wrap) : [];
			} else {
				data = {};
				form.querySelectorAll("[data-field]").forEach((el) => {
					const kind = el.dataset.kind || "text";
					data[el.dataset.field] = kind === "list" ? lines(el.value) : el.value;
				});
				form.querySelectorAll("[data-records]").forEach((wrap) => {
					data[wrap.dataset.records] = collectRows(wrap);
				});
			}

			const field = form.querySelector("[data-data-field]");
			if (field) field.value = JSON.stringify(data);
		});
	});
})();
