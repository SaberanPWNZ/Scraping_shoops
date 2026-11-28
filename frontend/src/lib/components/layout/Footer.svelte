<footer class="mt-16 relative">
    <div class="h-px w-full" style="background: linear-gradient(to right, transparent, rgba(124,58,237,0.4), rgba(167,139,250,0.5), rgba(124,58,237,0.4), transparent);"></div>

    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div class="flex flex-col sm:flex-row items-center justify-between gap-6">

            <div class="flex items-center gap-3">
                <div class="flex items-center justify-center w-8 h-8 rounded-lg bg-gradient-to-br from-violet-500 to-violet-800" style="box-shadow: 0 0 12px rgba(124,58,237,0.4);">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M2 12h3.5l2-5.5 3.5 11 2.5-8.5 2 5.5 1.5-2.5H22" />
                    </svg>
                </div>
                <div>
                    <p class="text-sm font-bold text-white">Price<span style="background: linear-gradient(90deg,#a78bfa,#7c3aed); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">Pulse</span></p>
                    <p class="text-[10px] text-slate-600 mt-0.5">© {new Date().getFullYear()} Усі права захищені</p>
                </div>
            </div>

            <nav class="flex items-center gap-1">
                {#each [{ href: '/items', label: 'Товари' }, { href: '/partners', label: 'Партнери' }, { href: '/tasks', label: 'Завдання' }] as link (link.href)}
                    <a href={link.href} class="px-3 py-1.5 text-xs text-slate-500 hover:text-violet-400 rounded-lg hover:bg-white/5 transition-all duration-200">
                        {link.label}
                    </a>
                {/each}
            </nav>

            <div class="flex items-center gap-2">
                <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-semibold tracking-wide" style="background: rgba(124,58,237,0.12); border: 1px solid rgba(124,58,237,0.25); color: #a78bfa;">
                    <span class="w-1.5 h-1.5 rounded-full bg-violet-400 animate-pulse"></span>
                    v2.0
                </span>
            </div>

        </div>
    </div>
</footer>
