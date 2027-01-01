const escapeHtml = (value) => String(value ?? "").replace(/[&<>'"]/g, (character) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;",
})[character]);

const OPTIONS = [
  ["leather", "LEATHER", "too tough"],
  ["optimal", "OPTIMAL", "just right"],
  ["jello", "JELLO", "too mushy"],
];

export function resultBadgeMarkup(cook) {
  if (!cook?.result) return "";
  const result = escapeHtml(cook.result);
  return `<span class="cook-result-badge result-${result}">RATED ${result}</span>`;
}

function resultSummary(cook) {
  const label = escapeHtml(String(cook.result || "").toUpperCase());
  const percent = cook.result_doneness_pct == null ? NaN : Number(cook.result_doneness_pct);
  const target = cook.result_target == null ? NaN : Number(cook.result_target);
  if (!Number.isFinite(percent) || !Number.isFinite(target)) return `Rated ${label}`;
  return `Rated ${label} at ${Math.round(percent)}% (target ${Math.round(target)}%)`;
}

export function cookRatingMarkup(cook) {
  const content = cook?.result
    ? `<p class="cook-rating-summary">${resultSummary(cook)}</p><div class="next-cook-placeholder" aria-hidden="true"></div>`
    : `<div class="cook-rating-buttons">${OPTIONS.map(([value, label, caption]) => (
      `<button class="cook-rating-button result-${value}" type="button" data-result="${value}"><strong>${label}</strong><span>${caption}</span></button>`
    )).join("")}</div><p class="cook-rating-message" role="status" aria-live="polite"></p>`;
  return `<section class="board cook-rating" data-cook-rating="${escapeHtml(cook?.id)}"><h2 class="hd">How did it turn out?</h2>${content}</section>`;
}

export function bindCookRating(root, cook, { update, getCook }) {
  const buttons = [...root.querySelectorAll("[data-result]")];
  if (!buttons.length) return;
  buttons.forEach((button) => button.addEventListener("click", async () => {
    buttons.forEach((item) => { item.disabled = true; });
    try {
      const updated = await update(cook.id, { result: button.dataset.result });
      const parent = root.parentElement;
      root.outerHTML = cookRatingMarkup(updated);
      parent?.querySelectorAll("[data-cook-result-badge]").forEach((badge) => {
        badge.innerHTML = resultBadgeMarkup(updated);
      });
    } catch (error) {
      if (error?.status === 409) {
        const existing = await getCook(cook.id);
        const parent = root.parentElement;
        root.outerHTML = cookRatingMarkup(existing);
        parent?.querySelectorAll("[data-cook-result-badge]").forEach((badge) => {
          badge.innerHTML = resultBadgeMarkup(existing);
        });
        return;
      }
      const message = root.querySelector(".cook-rating-message");
      if (message) message.textContent = error?.message || "Could not save the rating.";
      buttons.forEach((item) => { item.disabled = false; });
    }
  }));
}
