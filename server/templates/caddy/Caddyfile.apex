
# --- Основной домен: служебные файлы Matrix ---
${DOMAIN} {
	import wellknown
	handle {
		redir https://${WEB_HOST}{uri}
	}
}
