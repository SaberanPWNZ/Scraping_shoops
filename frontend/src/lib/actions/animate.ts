interface ScrollRevealOptions {
	delay?: number;
	threshold?: number;
}

export function scrollReveal(node: HTMLElement, options: ScrollRevealOptions = {}) {
	const { delay = 0, threshold = 0.15 } = options;

	node.classList.add('reveal-hidden');
	if (delay) node.style.transitionDelay = `${delay}ms`;

	const observer = new IntersectionObserver(
		(entries) => {
			entries.forEach((entry) => {
				if (entry.isIntersecting) {
					node.classList.remove('reveal-hidden');
					node.classList.add('reveal-visible');
					observer.disconnect();
				}
			});
		},
		{ threshold }
	);

	observer.observe(node);

	return {
		destroy() {
			observer.disconnect();
		}
	};
}
