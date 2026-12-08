/* gamesync translations, used by the dashboard (app.js) and the panel inside Steam (steam.js).
 *
 * Keys are the English text exactly as it appears; {name} marks a part that changes (a number,
 * a game, a PC...; {n} and {m} only match numbers). That part is translated too when it is itself in the list, so "Synced
 * {when}" + "today {time}" gives "Sincronizado hoje 14:05". Text that isn't listed (game names,
 * folders, error details from rclone) stays as it is.
 *
 * To add a language: copy the PT block, translate the right-hand side, add it to LANGS.
 */
(function (root) {
  "use strict";

  var PT = {
    // ---------- times and amounts
    "never": "nunca",
    "just now": "agora mesmo",
    "{n} min ago": "há {n} min",
    "{n} h ago": "há {n} h",
    "{n} d ago": "há {n} d",
    "today {t}": "hoje {t}",
    "yesterday {t}": "ontem {t}",
    "{n} file": "{n} arquivo",
    "{n} files": "{n} arquivos",
    "{n} file · {s}": "{n} arq. · {s}",
    "{n} files · {s}": "{n} arq. · {s}",
    "{n} game": "{n} jogo",
    "{n} games": "{n} jogos",
    "{n} session": "{n} sessão",
    "{n} sessions": "{n} sessões",
    "{n} report": "{n} relato",
    "{n} reports": "{n} relatos",
    "{n} reports · lately {t}": "{n} relatos · recentemente {t}",
    "{n} report · lately {t}": "{n} relato · recentemente {t}",
    "{n} folder": "{n} pasta",
    "{n} folders": "{n} pastas",
    "{n} day": "{n} dia",
    "{n} days": "{n} dias",
    "{n} reviews": "{n} análises",
    "{n} more save folder": "mais {n} pasta de saves",
    "{n} more save folders": "mais {n} pastas de saves",

    // ---------- page frame
    "Loading…": "Carregando…",
    "Refresh now": "Atualizar agora",
    "Your games": "Seus jogos",
    "Your play": "Suas jogatinas",
    "Other installed games": "Outros jogos instalados",
    "Not synced yet. Set up adds gamesync to the game's Launch Options.":
      "Ainda não sincronizados. Configurar adiciona o gamesync às opções de inicialização do jogo.",
    "System": "Sistema",
    "Game details": "Detalhes do jogo",
    "Open the dashboard from your terminal": "Abra o painel pelo terminal",
    "For your safety the dashboard only opens through a one-time link. Run:":
      "Por segurança, o painel só abre por um link de uso único. Rode:",
    "Not signed in": "Sessão não iniciada",
    "Offline — retrying": "Sem conexão — tentando de novo",
    "Updated just now": "Atualizado agora mesmo",
    "Updated {n} s ago": "Atualizado há {n} s",
    "Updated {n} min ago": "Atualizado há {n} min",
    "{n} of {m} OK": "{n} de {m} OK",
    "Cloud folder: {r}": "Pasta na nuvem: {r}",
    "Language": "Idioma",
    "Theme": "Tema",
    "Auto": "Automático",
    "Dark": "Escuro",
    "Light": "Claro",
    "OLED (pure black)": "OLED (preto puro)",
    "Cancel": "Cancelar",
    "Close": "Fechar",
    "Done": "Pronto",
    "Steam open": "Steam aberto",
    "Steam closed": "Steam fechado",
    "⚡ Fast sync": "⚡ Sincronização rápida",
    "Normal sync": "Sincronização normal",
    "No cloud yet": "Nenhuma nuvem ainda",

    // ---------- updates
    "gamesync {v} is available": "gamesync {v} está disponível",
    "You have {v}.": "Você tem a {v}.",
    "See what's new": "Veja as novidades",
    "Update with": "Atualize com",
    "in": "em",
    "Run the install command again to update.": "Rode o comando de instalação de novo para atualizar.",
    "Updating…": "Atualizando…",
    "Update now": "Atualizar agora",
    "Stop checking GitHub for new versions": "Parar de procurar novas versões no GitHub",
    "Turn off": "Desligar",
    "The update didn't finish. Details: {p}": "A atualização não terminou. Detalhes: {p}",
    "Turn on update checks": "Ligar a busca por atualizações",
    "Check for updates": "Procurar atualizações",
    "You have the latest version": "Você tem a versão mais recente",
    "Couldn't check right now": "Não deu para verificar agora",
    "Update checks turned on": "Busca por atualizações ligada",
    "Update checks turned off": "Busca por atualizações desligada",
    "Updating… the page reloads by itself in about a minute":
      "Atualizando… a página recarrega sozinha em cerca de um minuto",
    "This copy of gamesync wasn't installed by the installer, so it can't update itself. Run the install command again.":
      "Esta cópia do gamesync não foi instalada pelo instalador, então não consegue se atualizar. Rode o comando de instalação de novo.",
    "Couldn't download the update: {e}": "Não deu para baixar a atualização: {e}",
    "The update download looks wrong; try again later": "O download da atualização parece errado; tente mais tarde",
    "Couldn't start the update: {e}": "Não deu para iniciar a atualização: {e}",

    // ---------- game cards and states
    "In sync": "Sincronizado",
    "Playing on this PC": "Jogando neste PC",
    "Open on another PC": "Aberto em outro PC",
    "Open on {h}": "Aberto em {h}",
    "Newer saves in cloud": "Saves mais novos na nuvem",
    "Changes not uploaded": "Mudanças não enviadas",
    "Not in cloud yet": "Ainda não está na nuvem",
    "Launch Options not set": "Opções de inicialização não definidas",
    "Not installed here": "Não instalado aqui",
    "Cloud error": "Erro na nuvem",
    "Sync now": "Sincronizar",
    "Upload": "Enviar",
    "Download": "Baixar",
    "Set up": "Configurar",
    "Remove lock": "Remover trava",
    "Remove the lock?": "Remover a trava?",
    "another PC": "outro PC",
    "{g} is marked as open on {h} since {w}.\nOnly remove the lock if that PC crashed or is off. Otherwise its progress could be overwritten.":
      "{g} está marcado como aberto em {h} desde {w}.\nSó remova a trava se aquele PC travou ou está desligado. Senão, o progresso dele pode ser sobrescrito.",
    "Close Steam first: Steam rewrites Launch Options when it exits":
      "Feche o Steam primeiro: o Steam reescreve as opções de inicialização quando fecha",
    "No games synced yet. Pick one below and press Set up, or run:":
      "Nenhum jogo sincronizado ainda. Escolha um abaixo e clique em Configurar, ou rode:",
    "Since {w}": "Desde {w}",
    "Since {n} min ago": "Há {n} min",
    "Since just now": "Agora mesmo",
    "Synced {w} · {h}": "Sincronizado {w} · {h}",
    "Not synced yet": "Ainda não sincronizado",
    "Saves": "Saves",
    "Achievements": "Conquistas",
    "Achievements ({x})": "Conquistas ({x})",
    "Playtime": "Jogado",
    "of {n}": "de {n}",
    "{n} in cloud": "{n} na nuvem",
    "cloud {h}": "nuvem: {h}",
    "no local saves": "nenhum save local",
    "unlocked": "desbloqueadas",

    // ---------- scores
    "Metacritic score": "Nota no Metacritic",
    "Metacritic score: {n}": "Nota no Metacritic: {n}",
    "Runs on Linux: {t} (ProtonDB)": "Roda no Linux: {t} (ProtonDB)",
    "Show scores from Steam, ProtonDB and SteamSpy": "Mostrar notas do Steam, ProtonDB e SteamSpy",
    "Open on Metacritic": "Abrir no Metacritic",
    "critics": "críticos",
    "{l}: {p}% of {n} reviews are positive": "{l}: {p}% de {n} análises são positivas",
    "How well it runs on Linux, from {n} player reports. Open on ProtonDB":
      "Quão bem roda no Linux, segundo {n} relatos de jogadores. Abrir no ProtonDB",
    "No scores found for this game.": "Nenhuma nota encontrada para este jogo.",
    "From Steam, Metacritic, ProtonDB and SteamSpy ·": "Do Steam, Metacritic, ProtonDB e SteamSpy ·",
    "Game info turned on": "Informações dos jogos ligadas",
    "Game info turned off": "Informações dos jogos desligadas",
    "Overwhelmingly Positive": "Extremamente positivas",
    "Very Positive": "Muito positivas",
    "Positive": "Positivas",
    "Mostly Positive": "Ligeiramente positivas",
    "Mixed": "Neutras",
    "Mostly Negative": "Ligeiramente negativas",
    "Negative": "Negativas",
    "Very Negative": "Muito negativas",
    "Overwhelmingly Negative": "Extremamente negativas",
    "Players usually play": "Os jogadores costumam jogar",
    "You: {h}": "Você: {h}",
    "You've played more than most players": "Você jogou mais que a maioria dos jogadores",
    "You're at {p}% of that": "Você está em {p}% disso",
    "You haven't played it yet": "Você ainda não jogou",
    "Median playtime of people who own it on Steam, average {a}, {o} owners. Estimates from SteamSpy. Not the same as time to beat: it counts everyone, including people who stopped early.":
      "Tempo de jogo mediano de quem tem o jogo no Steam, média de {a}, {o} donos. Estimativas do SteamSpy. Não é o mesmo que tempo para zerar: conta todo mundo, inclusive quem parou cedo.",
    "Median playtime of people who own it on Steam, average {a}. Estimates from SteamSpy. Not the same as time to beat: it counts everyone, including people who stopped early.":
      "Tempo de jogo mediano de quem tem o jogo no Steam, média de {a}. Estimativas do SteamSpy. Não é o mesmo que tempo para zerar: conta todo mundo, inclusive quem parou cedo.",
    "Median playtime of people who own it on Steam. Estimates from SteamSpy. Not the same as time to beat: it counts everyone, including people who stopped early.":
      "Tempo de jogo mediano de quem tem o jogo no Steam. Estimativas do SteamSpy. Não é o mesmo que tempo para zerar: conta todo mundo, inclusive quem parou cedo.",

    // ---------- playtime by PC
    "Playtime by PC": "Tempo de jogo por PC",
    "this PC": "este PC",
    "Laptop": "Notebook",
    "Handheld": "Portátil",
    "{n} session · last played {w}": "{n} sessão · jogou por último {w}",
    "{n} sessions · last played {w}": "{n} sessões · jogou por último {w}",
    "Not tracked": "Não registrado",
    "earlier, before gamesync counted per PC": "antes, quando o gamesync ainda não contava por PC",
    "Played before this version of gamesync, or without gamesync in the Launch Options":
      "Jogado antes desta versão do gamesync, ou sem o gamesync nas opções de inicialização",

    // ---------- play history
    "+{d} vs last week": "+{d} em relação à semana passada",
    "−{d} vs last week": "−{d} em relação à semana passada",
    "first week counted": "primeira semana contada",
    "nothing this week": "nada nesta semana",
    "This week": "Esta semana",
    "Streak": "Sequência",
    "played today": "jogou hoje",
    "play today to keep it": "jogue hoje para manter",
    "no days in a row yet": "nenhum dia seguido ainda",
    "Days in a row with at least one session": "Dias seguidos com pelo menos uma sessão",
    "Sessions": "Sessões",
    "this week": "nesta semana",
    "Longest session": "Sessão mais longa",
    "last 30 days": "últimos 30 dias",
    "{d}: not played": "{d}: não jogou",
    "Not played": "Não jogou",
    "Today": "Hoje",
    "Show fewer": "Mostrar menos",
    "Show all {n}": "Mostrar todas as {n}",
    "Recent sessions": "Sessões recentes",
    "No sessions yet. Play it through gamesync (Launch Options) and each session shows up here.":
      "Nenhuma sessão ainda. Jogue pelo gamesync (opções de inicialização) e cada sessão aparece aqui.",
    "Play a game through gamesync and your sessions, daily playtime and streaks show up here.":
      "Jogue algo pelo gamesync e suas sessões, tempo por dia e sequências aparecem aqui.",
    "Playtime per day · last 30 days": "Tempo de jogo por dia · últimos 30 dias",
    "Counted since {d}, for games started through gamesync": "Contado desde {d}, para jogos abertos pelo gamesync",

    // ---------- game details
    "Close the game first": "Feche o jogo primeiro",
    "The game is running on this PC": "O jogo está aberto neste PC",
    "Download from the cloud?": "Baixar da nuvem?",
    "This PC has save changes that are not in the cloud. They are backed up on this PC first, then replaced by the cloud saves.":
      "Este PC tem mudanças nos saves que não estão na nuvem. Elas ganham um backup neste PC primeiro e depois são substituídas pelos saves da nuvem.",
    "Set up Launch Options": "Configurar opções de inicialização",
    "Locked by {h} since {w}. Only do this if that PC crashed or is off.":
      "Travado por {h} desde {w}. Só faça isso se aquele PC travou ou está desligado.",
    "Status:": "Status:",
    "Cloud:": "Nuvem:",
    "nothing yet": "nada ainda",
    "· {w} from {h}": "· {w} de {h}",
    "This PC last saw:": "Este PC viu por último:",
    "Launch Options:": "Opções de inicialização:",
    "Needs:": "Precisa de:",
    "Save folder:": "Pasta de saves:",
    "empty": "vazio",
    "Saves & history": "Saves e histórico",
    "Play history": "Histórico de jogo",
    "Current saves · rev {n}": "Saves atuais · rev {n}",
    "in cloud": "na nuvem",
    "{d} · from {h}": "{d} · de {h}",
    "Restore": "Restaurar",
    "Restore these saves?": "Restaurar estes saves?",
    "Saves backed up {d} (rev {r}) become the current saves on all your PCs.\n\nYour current saves (rev {c}) are backed up first, so you can go back.":
      "Os saves do backup de {d} (rev {r}) viram os saves atuais em todos os seus PCs.\n\nSeus saves atuais (rev {c}) ganham um backup antes, então dá para voltar.",
    "Saves backed up {d} become the current saves on all your PCs.\n\nYour current saves (rev {c}) are backed up first, so you can go back.":
      "Os saves do backup de {d} viram os saves atuais em todos os seus PCs.\n\nSeus saves atuais (rev {c}) ganham um backup antes, então dá para voltar.",
    "Backup of rev {n}": "Backup da rev {n}",
    "same as current": "igual ao atual",
    // ---------- activity and the bell (v0.21)
    "Activity": "Atividade",
    "Everything gamesync did, on all your PCs": "Tudo o que o gamesync fez, em todos os seus PCs",
    "Needs you": "Precisa de você",
    "Things that need you": "Coisas que precisam de você",
    "Open": "Abrir",
    "Dismiss": "Dispensar",
    "Show": "Mostrar",
    "See all activity": "Ver toda a atividade",
    "Nothing needs you. All good.": "Nada precisa de você. Tudo certo.",
    "Everything": "Tudo",
    "Syncs": "Sincronizações",
    "Play": "Jogo",
    "Backups": "Backups",
    "Problems": "Problemas",
    "Yesterday": "Ontem",
    "All games": "Todos os jogos",
    "Game": "Jogo",
    "On all your PCs: syncs, play sessions, backups and problems": "Em todos os seus PCs: sincronizações, sessões de jogo, backups e problemas",
    "Nothing here yet.": "Nada aqui ainda.",
    "Nothing yet. Play a game and its syncs show up here.": "Nada ainda. Jogue algo e as sincronizações aparecem aqui.",
    "Show more": "Mostrar mais",
    "Played {x}": "Jogou {x}",
    "Uploaded saves (rev {n})": "Saves enviados (rev {n})",
    "Downloaded saves (rev {n}, from {host})": "Saves baixados (rev {n}, de {host})",
    "Saves changed on this PC and on {host}: waiting for your choice": "Os saves mudaram neste PC e em {host}: esperando a sua escolha",
    "Saves changed on this PC and on {host}: nothing uploaded until you choose": "Os saves mudaram neste PC e em {host}: nada é enviado até você escolher",
    "Not uploaded: {host} uploaded newer saves (rev {n})": "Não enviado: {host} enviou saves mais novos (rev {n})",
    "Upload held: {n} of {m} save files here": "Envio segurado: {n} de {m} arquivos de save aqui",
    "Kept the cloud saves; this PC's are kept as a backup": "Ficou com os saves da nuvem; os deste PC viraram backup",
    "Kept this PC's saves; the cloud's are kept as a backup": "Ficou com os saves deste PC; os da nuvem viraram backup",
    "Backup {x} made": "Backup {x} feito",
    "Backup {x} deleted": "Backup {x} apagado",
    "Restored the saves from {x}": "Saves restaurados de {x}",
    "Cloud sync failed before the game: {x}": "A sincronização falhou antes do jogo: {x}",
    "Upload failed: {x}": "O envio falhou: {x}",
    "+{n} achievement ({m} unlocked)": "+{n} conquista ({m} desbloqueadas)",
    "+{n} achievements ({m} unlocked)": "+{n} conquistas ({m} desbloqueadas)",
    "Started without gamesync (its Launch Options don't have it)": "Iniciado sem o gamesync (as Opções de Inicialização não têm ele)",
    "Started without gamesync": "Iniciado sem o gamesync",
    "{name}: the saves changed on this PC and on {host}": "{name}: os saves mudaram neste PC e em {host}",
    "{name}: this PC has {n}, the cloud has {m}": "{name}: este PC tem {n}, a nuvem tem {m}",
    "Still open on {host}?": "Ainda aberto em {host}?",
    "{name} is marked as open there since {x}. If that PC crashed or is off, remove the lock.":
      "{name} está marcado como aberto lá desde {x}. Se aquele PC travou ou está desligado, remova a trava.",
    "{name}: its Launch Options don't have gamesync, so its saves aren't checked before it starts. Set it up.":
      "{name}: as Opções de Inicialização não têm o gamesync, então os saves não são conferidos antes de começar. Configure.",
    "Sync failed": "A sincronização falhou",
    // ---------- Steam's playtime behind the cloud's (v0.22)
    "Steam's playtime is behind": "O tempo de jogo da Steam está atrasado",
    "{name}: Steam shows {a}, the cloud has {b}": "{name}: a Steam mostra {a}, a nuvem tem {b}",
    "Steam shows {a}, the cloud has {b}": "A Steam mostra {a}, a nuvem tem {b}",
    "Fix in Steam": "Corrigir na Steam",
    "Fix Steam's playtime?": "Corrigir o tempo de jogo da Steam?",
    "Steam closes for a moment and opens again by itself, so the cloud's playtime can be written into it.":
      "A Steam fecha por um instante e abre de novo sozinha, para o tempo de jogo da nuvem ser gravado nela.",
    "Steam's playtime fixed: {a} -> {b}": "Tempo de jogo da Steam corrigido: {a} -> {b}",
    "Steam's playtime is already up to date ({a})": "O tempo de jogo da Steam já está em dia ({a})",
    "The game is open. Close it first.": "O jogo está aberto. Feche primeiro.",
    "Fix it in the gamesync dashboard (Steam closes for a moment).":
      "Corrija no painel do gamesync (a Steam fecha por um instante).",
    // ---------- named backups, Game Mode (v0.20)
    "Name it, like: before the final boss": "Dê um nome, tipo: antes do chefe final",
    "Backup name": "Nome do backup",
    "Back up now": "Fazer backup agora",
    "Give the backup a name": "Dê um nome para o backup",
    "Backs up the saves on this PC. gamesync never deletes named backups.":
      "Faz backup dos saves deste PC. O gamesync nunca apaga backups com nome.",
    "Backs up the cloud saves. gamesync never deletes named backups.":
      "Faz backup dos saves da nuvem. O gamesync nunca apaga backups com nome.",
    "A backup you named. gamesync never deletes it; you can.":
      "Um backup que você nomeou. O gamesync nunca apaga; você pode apagar.",
    "named": "com nome",
    "Delete this backup": "Apagar este backup",
    "Delete": "Apagar",
    "Delete this backup?": "Apagar este backup?",
    "{x} will be deleted from the cloud. This can't be undone.": "{x} será apagado da nuvem. Não dá para desfazer.",
    "cloud saves (rev {n})": "saves da nuvem (rev {n})",
    "cloud saves": "saves da nuvem",
    "saves from {host}": "saves de {host}",
    "backed up this PC's saves as {x} (kept until you delete it)": "backup dos saves deste PC feito como {x} (guardado até você apagar)",
    "backed up the cloud saves as {x} (kept until you delete it)": "backup dos saves da nuvem feito como {x} (guardado até você apagar)",
    "deleted the backup {x}": "backup {x} apagado",
    "gamesync keeps running in Game Mode": "O gamesync continua rodando no Modo de Jogo",
    "It stays on when you switch between Desktop and Game Mode": "Ele continua ligado quando você troca entre o Modo Desktop e o Modo de Jogo",
    "gamesync may stop in Game Mode": "O gamesync pode parar no Modo de Jogo",
    "Switching between Desktop and Game Mode can stop background programs. Keep gamesync running so it syncs there too.":
      "Trocar entre o Modo Desktop e o Modo de Jogo pode parar programas em segundo plano. Mantenha o gamesync rodando para ele sincronizar lá também.",
    "Keep it running": "Manter rodando",
    "Done: gamesync keeps running when you switch to Game Mode.": "Pronto: o gamesync continua rodando quando você muda para o Modo de Jogo.",
    // ---------- both changed / upload held (v0.18)
    "Changed here and in the cloud": "Mudou aqui e na nuvem",
    "Upload held: files missing here": "Envio segurado: faltam arquivos aqui",
    "Choose saves": "Escolher saves",
    "Check": "Verificar",
    "Which saves do you want to keep?": "Quais saves você quer manter?",
    "The saves changed on this PC and on {host} since the last sync. Pick one. The other one is kept as a backup in the cloud, so you can go back.":
      "Os saves mudaram neste PC e em {host} desde a última sincronização. Escolha um. O outro fica guardado como backup na nuvem, então dá para voltar.",
    "The game is waiting for your choice.": "O jogo está esperando a sua escolha.",
    "Use the cloud saves ({host})": "Usar os saves da nuvem ({host})",
    "Keep this PC's saves": "Manter os saves deste PC",
    "Upload held: save files are missing here": "Envio segurado: faltam arquivos de save aqui",
    "{n} save file": "{n} arquivo de save",
    "{n} save files": "{n} arquivos de save",
    "This PC has {x}, the cloud has {n}. Uploading would delete them in the cloud too, so gamesync waits for you.":
      "Este PC tem {x}, a nuvem tem {n}. Enviar apagaria eles na nuvem também, então o gamesync espera por você.",
    "Download the cloud saves": "Baixar os saves da nuvem",
    "Upload anyway": "Enviar mesmo assim",
    "Upload anyway?": "Enviar mesmo assim?",
    "The cloud saves become this PC's {x} on all your PCs. The cloud saves you have now are backed up first.":
      "Os saves deste PC ({x}) passam a ser os da nuvem em todos os seus PCs. Os saves que estão na nuvem agora são guardados em backup antes.",
    "Kept: rev {n} from {host}": "Guardado: rev {n} de {host}",
    "Kept: saves from {host}": "Guardado: saves de {host}",
    "kept": "guardado",
    "Kept when you chose between two versions. Not removed with the other backups.":
      "Guardado quando você escolheu entre duas versões. Não é apagado junto com os outros backups.",
    "The saves changed on this PC and on {host} since the last sync. Keep one; the other is kept as a backup in the cloud.":
      "Os saves mudaram neste PC e em {host} desde a última sincronização. Mantenha um; o outro fica como backup na nuvem.",
    "The game is waiting for your choice. The saves changed on this PC and on {host} since the last sync. Keep one; the other is kept as a backup in the cloud.":
      "O jogo está esperando a sua escolha. Os saves mudaram neste PC e em {host} desde a última sincronização. Mantenha um; o outro fica como backup na nuvem.",
    "Upload held: this PC has {n} save files, the cloud has {m}. Files look deleted here.":
      "Envio segurado: este PC tem {n} arquivos de save, a nuvem tem {m}. Parece que arquivos foram apagados aqui.",
    "No saves in the cloud yet.": "Nenhum save na nuvem ainda.",
    "No saves in the cloud yet": "Nenhum save na nuvem ainda",
    "Activity on this PC": "Atividade neste PC",

    // ---------- other save folders
    "Other save folders": "Outras pastas de saves",
    "Sync these too": "Sincronizar estas também",
    "Turn on the save finder": "Ligar o localizador de saves",
    "The save finder is off.": "O localizador de saves está desligado.",
    "Looking up where this game keeps its saves…": "Procurando onde este jogo guarda os saves…",
    "not on this PC yet · comes with the next download": "ainda não está neste PC · vem no próximo download",
    "too broad to sync safely": "ampla demais para sincronizar com segurança",
    "too big (over 2,000 files or 2 GB)": "grande demais (mais de 2.000 arquivos ou 2 GB)",
    "inside another folder in this list": "dentro de outra pasta desta lista",
    "This game also keeps something in the Windows registry. gamesync can't sync that part.":
      "Este jogo também guarda algo no registro do Windows. O gamesync não consegue sincronizar essa parte.",
    "Save changes": "Salvar mudanças",
    "Sync these folders too?": "Sincronizar estas pastas também?",
    "gamesync will upload {x} now and keep it in step on all your PCs, with backups like your other saves.":
      "O gamesync vai enviar {x} agora e mantê-la igual em todos os seus PCs, com backups como seus outros saves.",
    "gamesync will upload {x} now and keep them in step on all your PCs, with backups like your other saves.":
      "O gamesync vai enviar {x} agora e mantê-las iguais em todos os seus PCs, com backups como seus outros saves.",
    "Sync them": "Sincronizar",
    "Stop syncing these": "Parar de sincronizar estas",
    "Stop syncing these folders?": "Parar de sincronizar estas pastas?",
    "They stay on this PC and in the cloud. gamesync just stops keeping them in step.":
      "Elas continuam neste PC e na nuvem. O gamesync só deixa de mantê-las iguais.",
    "Stop syncing": "Parar de sincronizar",
    "Save locations from": "Locais de saves do",
    "(PCGamingWiki) · only saves, not settings ·": "(PCGamingWiki) · só saves, não configurações ·",
    "Syncing {x}": "Sincronizando {x}",
    "Other save folders: off": "Outras pastas de saves: desligadas",
    "Save finder turned on": "Localizador de saves ligado",
    "Save finder turned off": "Localizador de saves desligado",
    "Not a save folder gamesync can sync: {p}": "Não é uma pasta de saves que o gamesync pode sincronizar: {p}",
    "not on this PC": "não está neste PC",
    "the game saved here while you played": "o jogo salvou aqui enquanto você jogava",
    "the game wrote here while you played": "o jogo escreveu aqui enquanto você jogava",
    "None found yet. gamesync looks again after you play. If you know where the game saves, add the folder below.":
      "Nenhuma encontrada ainda. O gamesync procura de novo depois que você joga. Se você sabe onde o jogo salva, adicione a pasta abaixo.",
    "Folder to sync": "Pasta para sincronizar",
    "Folder path, e.g. C:\\Users\\steamuser\\Documents\\My Game\\Saves": "Caminho da pasta, ex.: C:\\Users\\steamuser\\Documents\\Meu Jogo\\Saves",
    "Add folder": "Adicionar pasta",
    "Sync this folder too?": "Sincronizar esta pasta também?",
    "gamesync uploads it now and keeps it in step on all your PCs, with backups like your other saves. It must be inside this game's Proton folder or game folder.":
      "O gamesync envia ela agora e a mantém igual em todos os seus PCs, com backups como seus outros saves. Ela precisa estar dentro da pasta do Proton ou da pasta do jogo.",
    "Sync it": "Sincronizar",
    "(PCGamingWiki) and from what the game wrote while you played ·": "(PCGamingWiki) e do que o jogo escreveu enquanto você jogava ·",
    "Ludusavi's save list is off.": "A lista de saves do Ludusavi está desligada.",
    "Turn on the save list": "Ligar a lista de saves",
    "Saves not synced?": "Saves não sincronizados?",
    "{name} saved files in {where}, which gamesync doesn't sync yet. Open the game to sync them.":
      "{name} salvou arquivos em {where}, que o gamesync ainda não sincroniza. Abra o jogo para sincronizar.",
    "{where} (and {n} more folder)": "{where} (e mais {n} pasta)",
    "{where} (and {n} more folders)": "{where} (e mais {n} pastas)",
    "No saves synced": "Nenhum save sincronizado",
    "{name}: gamesync found no save files for this game. If it has saves, open the game and add their folder.":
      "{name}: o gamesync não encontrou arquivos de save deste jogo. Se ele tem saves, abra o jogo e adicione a pasta.",
    "{x} is inside another folder you chose": "{x} está dentro de outra pasta que você escolheu",
    "Type or paste the folder's path": "Digite ou cole o caminho da pasta",
    "Not found on this PC: {p}": "Não encontrada neste PC: {p}",
    "{x} is too broad to sync safely: pick the game's own folder inside it":
      "{x} é ampla demais para sincronizar com segurança: escolha a pasta do próprio jogo dentro dela",
    "That folder isn't inside this game's Proton folder or game folder (or a game's own hidden folder in your home)":
      "Essa pasta não está dentro da pasta do Proton ou da pasta do jogo (nem é uma pasta oculta do próprio jogo na sua home)",
    "Use the full path, like ~/.local/share/… or C:\\Users\\…": "Use o caminho completo, como ~/.local/share/… ou C:\\Users\\…",
    "Only folders on C: (inside the game's Proton folder) can be synced": "Só pastas no C: (dentro da pasta do Proton do jogo) podem ser sincronizadas",

    // ---------- achievements
    "Recent": "Recentes",
    "Most common": "Mais comuns",
    "Rarest": "Mais raras",
    "Sort achievements": "Ordenar conquistas",
    "Hidden achievement": "Conquista oculta",
    "Unlocked": "Desbloqueada",
    "Unlocked {w}": "Desbloqueada {w}",
    "Keep playing to find out": "Continue jogando para descobrir",
    "Locked": "Bloqueada",
    "{p}% of players have this": "{p}% dos jogadores têm esta",
    "{p}% of players have this (rare)": "{p}% dos jogadores têm esta (rara)",
    "Steam has no achievement list for this game on this PC yet.":
      "O Steam ainda não tem a lista de conquistas deste jogo neste PC.",
    "Rarest you have:": "A mais rara que você tem:",
    "· only {p} of players": "· só {p} dos jogadores",
    "Easiest left": "Mais fáceis que faltam",
    "All achievements": "Todas as conquistas",

    // ---------- welcome wizard
    "You're all set": "Tudo pronto",
    "Welcome to gamesync": "Bem-vindo ao gamesync",
    "Keep your game saves, achievements and playtime the same on every PC. Two quick steps:":
      "Deixe seus saves, conquistas e tempo de jogo iguais em todos os PCs. Dois passos rápidos:",
    "Connect a cloud": "Conectar uma nuvem",
    "Pick your games": "Escolher seus jogos",
    "One thing is missing": "Falta uma coisa",
    "rclone (the program gamesync uses to talk to the cloud) isn't installed. Run the gamesync installer again; it installs it for you.":
      "O rclone (o programa que o gamesync usa para falar com a nuvem) não está instalado. Rode o instalador do gamesync de novo; ele instala para você.",
    "Signed in!": "Conectado!",
    "Sign in to {c}": "Entrar em {c}",
    "Finishing the connection to {c}… this takes a few seconds.": "Terminando a conexão com {c}… leva alguns segundos.",
    "A browser tab opened for you to sign in to {c}. Sign in, allow access, then come back here.":
      "Uma aba do navegador abriu para você entrar em {c}. Entre, permita o acesso e volte aqui.",
    "No tab?": "Nenhuma aba?",
    "Open the sign-in page": "Abrir a página de login",
    "This page moves on by itself when you're done.": "Esta página avança sozinha quando você terminar.",
    "Where should gamesync keep your saves?": "Onde o gamesync deve guardar seus saves?",
    "Pick a cloud you already have. A browser tab opens so you can sign in. Your saves go into a folder called GameSync there; they're small, so the free space is plenty.":
      "Escolha uma nuvem que você já tem. Uma aba do navegador abre para você entrar. Seus saves vão para uma pasta chamada GameSync lá; são pequenos, então o espaço grátis sobra.",
    "That didn't work: {e}": "Não deu certo: {e}",
    "Sign in with Google": "Entrar com Google",
    "Sign in with Microsoft": "Entrar com Microsoft",
    "Sign in with Dropbox": "Entrar com Dropbox",
    "Sign in": "Entrar",
    "Recommended": "Recomendado",
    "Or use a cloud that's already connected on this PC:": "Ou use uma nuvem que já está conectada neste PC:",
    "Use this": "Usar esta",
    "{c} connected": "{c} conectado",
    "Using {r}": "Usando {r}",
    "Pick the games to sync": "Escolha os jogos para sincronizar",
    "gamesync adds itself to each game's Launch Options in Steam. Then it brings your latest saves right before the game starts, and uploads them right after it closes.":
      "O gamesync se adiciona às opções de inicialização de cada jogo no Steam. Aí ele traz seus saves mais recentes logo antes do jogo abrir e envia logo depois que ele fecha.",
    "No installed Steam games found. Install a game in Steam, then come back.":
      "Nenhum jogo do Steam instalado. Instale um jogo no Steam e volte.",
    "Pick at least one game": "Escolha pelo menos um jogo",
    "Close Steam and set up {x}": "Fechar o Steam e configurar {x}",
    "Set up {x}": "Configurar {x}",
    "Already synced": "Já sincronizado",
    "Select all": "Selecionar todos",
    "Skip for now": "Pular por enquanto",
    "Finish": "Concluir",
    "All your installed games are already synced.": "Todos os seus jogos instalados já estão sincronizados.",
    "{x} to pick from": "{x} para escolher",
    "Steam needs to be closed to change Launch Options. It closes for a moment and opens again by itself.":
      "O Steam precisa estar fechado para mudar as opções de inicialização. Ele fecha por um momento e abre de novo sozinho.",
    "Go to the dashboard": "Ir para o painel",
    "Done!": "Pronto!",
    "Play as usual.": "Jogue normalmente.",
    "gamesync brings your latest saves before a game starts and uploads them when it closes.":
      "O gamesync traz seus saves mais recentes antes de um jogo abrir e envia quando ele fecha.",
    "On your other PC:": "No seu outro PC:",
    "install gamesync, sign in to the same cloud account and pick the same games.":
      "instale o gamesync, entre na mesma conta de nuvem e escolha os mesmos jogos.",
    "Something wrong?": "Algo errado?",
    "The dashboard shows what's going on and keeps backups of your saves.":
      "O painel mostra o que está acontecendo e guarda backups dos seus saves.",

    // ---------- system checks (from the service)
    "No cloud connected": "Nenhuma nuvem conectada",
    "Connect Google Drive, OneDrive or Dropbox to start syncing": "Conecte Google Drive, OneDrive ou Dropbox para começar a sincronizar",
    "Cloud connected": "Nuvem conectada",
    "Can't reach the cloud": "Não dá para alcançar a nuvem",
    "Fast sync engine": "Sincronização rápida",
    "Fast sync engine off": "Sincronização rápida desligada",
    "rclone stays connected, so each step takes a fraction of a second":
      "o rclone fica conectado, então cada passo leva uma fração de segundo",
    "Start the gamesync service for faster syncing": "Inicie o serviço do gamesync para sincronizar mais rápido",
    "Steam found": "Steam encontrado",
    "{r} · account {a}": "{r} · conta {a}",
    "Steam not found": "Steam não encontrado",
    "Steam can find gamesync": "O Steam encontra o gamesync",
    "gamesync not in PATH": "gamesync não está no PATH",
    "Launch Options can use 'gamesync run %command%'": "As opções de inicialização podem usar 'gamesync run %command%'",
    "Install with ./install.sh so Steam finds the command": "Instale com ./install.sh para o Steam achar o comando",
    "\"Steam (gamesync)\" launcher installed": "Atalho \"Steam (gamesync)\" instalado",
    "No \"Steam (gamesync)\" launcher": "Sem o atalho \"Steam (gamesync)\"",
    "Brings playtime and achievements from your other PCs into Steam when it starts":
      "Traz o tempo de jogo e as conquistas dos seus outros PCs para o Steam quando ele abre",
    "CloudRedirect's achievements sync is off": "A sincronização de conquistas do CloudRedirect está desligada",
    "Games played through SLSsteam get their achievements from CloudRedirect. With this off, Steam can't load them and the library shows none.":
      "Jogos rodados pelo SLSsteam pegam as conquistas do CloudRedirect. Com isso desligado, o Steam não consegue carregá-las e a biblioteca não mostra nenhuma.",
    "Turn it on": "Ligar",
    "CloudRedirect's copy is missing {n} achievement": "Falta {n} conquista na cópia do CloudRedirect",
    "CloudRedirect's copy is missing {n} achievements": "Faltam {n} conquistas na cópia do CloudRedirect",
    "When Steam starts, CloudRedirect writes its copy over Steam's file, so these would be lost. The gamesync service fixes this on its own within seconds.":
      "Quando o Steam abre, o CloudRedirect escreve a cópia dele por cima do arquivo do Steam, e estas se perderiam. O serviço do gamesync corrige isso sozinho em segundos.",
    "Update it now": "Atualizar agora",
    "CloudRedirect's achievements are up to date": "As conquistas do CloudRedirect estão em dia",
    "gamesync copies new unlocks into CloudRedirect, so it can't erase them when Steam starts":
      "O gamesync copia novos desbloqueios para o CloudRedirect, então ele não consegue apagá-los quando o Steam abre",
    "CloudRedirect's achievements sync is on. Restart Steam to load your achievements.":
      "A sincronização de conquistas do CloudRedirect está ligada. Reinicie o Steam para carregar suas conquistas.",
    "gamesync button is in Steam": "O botão do gamesync está no Steam",
    "Look for \"gamesync\" in Steam's top menu": "Procure \"gamesync\" no menu de cima do Steam",
    "gamesync button shows when Steam is open": "O botão do gamesync aparece quando o Steam está aberto",
    "Adding the gamesync button to Steam…": "Adicionando o botão do gamesync ao Steam…",
    "Can't add the gamesync button to Steam": "Não dá para adicionar o botão do gamesync ao Steam",
    "Couldn't create {f} in the Steam folder": "Não deu para criar {f} na pasta do Steam",
    "Restart Steam to show the gamesync button": "Reinicie o Steam para mostrar o botão do gamesync",
    "Steam only opens the connection the button uses when it starts": "O Steam só abre a conexão que o botão usa quando inicia",
    "Restart Steam": "Reiniciar o Steam",
    "Steam is opening again. The gamesync button shows a few seconds after it's open.":
      "O Steam está abrindo de novo. O botão do gamesync aparece alguns segundos depois.",

    // ---------- results of actions and "Activity on this PC" (from the service's log)
    "no saves in the cloud yet": "nenhum save na nuvem ainda",
    "saves already up to date (rev {n})": "saves já atualizados (rev {n})",
    "downloaded saves (rev {n}, from {h})": "saves baixados (rev {n}, de {h})",
    "no local saves in {p}": "nenhum save local em {p}",
    "saves unchanged, nothing to upload": "saves sem mudanças, nada para enviar",
    "uploaded saves (rev {n})": "saves enviados (rev {n})",
    "uploaded achievements ({n} unlocked)": "conquistas enviadas ({n} desbloqueadas)",
    "restored achievements ({n} unlocked)": "conquistas restauradas ({n} desbloqueadas)",
    "uploaded playtime ({n} min)": "tempo de jogo enviado ({n} min)",
    "restored playtime ({a} -> {b} min)": "tempo de jogo restaurado ({a} -> {b} min)",
    "couldn't upload Steam's playtime yet: {e}": "ainda não deu para enviar o tempo de jogo do Steam: {e}",
    "game exited (code {c}) after {n} min": "o jogo fechou (código {c}) depois de {n} min",
    "backup during play failed, retrying: {e}": "o backup durante o jogo falhou, tentando de novo: {e}",
    "couldn't update CloudRedirect's copy: {e}": "não deu para atualizar a cópia do CloudRedirect: {e}",
    "sync after the game took {n} s": "a sincronização depois do jogo levou {n} s",
    "updated CloudRedirect's copy of the achievements": "cópia das conquistas do CloudRedirect atualizada",
    "updated CloudRedirect's copy of the achievements (+{n})": "cópia das conquistas do CloudRedirect atualizada (+{n})",
    "updated CloudRedirect cloud stats": "estatísticas do CloudRedirect na nuvem atualizadas",
    "cloud stats.bin unreadable, ignoring": "stats.bin da nuvem ilegível, ignorando",
    "local stats file unreadable, ignoring": "arquivo de estatísticas local ilegível, ignorando",
    "Steam is open, so playtime and achievements will be restored the next time Steam starts with \"Steam (gamesync)\"":
      "o Steam está aberto, então o tempo de jogo e as conquistas serão restaurados na próxima vez que o Steam abrir pelo \"Steam (gamesync)\"",
    "was not locked": "não estava travado",
    "removed lock from {h}": "trava de {h} removida",
    "Launch Options set to: {o}": "opções de inicialização definidas como: {o}",
    "Launch Options set to: (empty)": "opções de inicialização definidas como: (vazio)",
    "closing Steam to remove {g} from gamesync": "fechando o Steam para remover {g} do gamesync",
    "deleted its saves, achievements and playtime from the cloud": "saves, conquistas e tempo de jogo apagados da nuvem",
    "removed from gamesync on this PC": "removido do gamesync neste PC",
    "{g} is running on this PC. Close it first.": "{g} está aberto neste PC. Feche primeiro.",
    "Remove from gamesync": "Remover do gamesync",
    "Remove {g} from gamesync?": "Remover {g} do gamesync?",
    "gamesync stops syncing it on this PC: it leaves the Launch Options and this list. The saves on this PC stay as they are.":
      "O gamesync para de sincronizar o jogo neste PC: ele sai das opções de inicialização e desta lista. Os saves neste PC continuam como estão.",
    "The copy in the cloud is kept, so your other PCs still have it and you can set the game up again later.":
      "A cópia na nuvem fica guardada, então seus outros PCs continuam com ela e você pode configurar o jogo de novo depois.",
    "Also delete its cloud copy (saves, achievements, playtime and backups) for all your PCs. This can't be undone.":
      "Apagar também a cópia na nuvem (saves, conquistas, tempo de jogo e backups) para todos os seus PCs. Não dá para desfazer.",
    "Steam closes and opens again to change the Launch Options.": "O Steam fecha e abre de novo para mudar as opções de inicialização.",
    "Remove": "Remover",
    "restored the saves from {t}": "saves de {t} restaurados",
    "skipped {p} (not a safe place on this PC)": "{p} ignorada (não é um lugar seguro neste PC)",
    "couldn't download {p}: {e}": "não deu para baixar {p}: {e}",
    "stopped syncing the other save folders (the cloud copy is kept)":
      "parou de sincronizar as outras pastas de saves (a cópia na nuvem fica guardada)",
    "now also syncing {x}": "agora também sincronizando {x}",
    "Already busy with this game, try again in a moment": "Já está ocupado com este jogo, tente de novo em um instante",
    "Unknown backup": "Backup desconhecido",
    "Unknown action": "Ação desconhecida",
    "Unknown fix": "Correção desconhecida",
    "Unknown cloud": "Nuvem desconhecida",
    "The game is open on {h}. Close it first.": "O jogo está aberto em {h}. Feche-o primeiro.",
    "Steam didn't close. Close it yourself and open it again.": "O Steam não fechou. Feche você mesmo e abra de novo.",
    "Steam didn't close. Close it yourself and try again.": "O Steam não fechou. Feche você mesmo e tente de novo.",
    "Steam didn't close within 90 seconds, so nothing was changed. Close Steam yourself (Steam menu → Exit), then try again.":
      "O Steam não fechou em 90 segundos, então nada foi mudado. Feche o Steam você mesmo (menu Steam → Sair) e tente de novo.",
    "rclone is not installed. Run the gamesync installer again.": "O rclone não está instalado. Rode o instalador do gamesync de novo.",
    "Already waiting for a sign-in": "Já esperando um login",
    "Can't control Steam here (xdg-open missing). Close Steam yourself.":
      "Não dá para controlar o Steam aqui (falta o xdg-open). Feche o Steam você mesmo.",
    "Language: English": "Idioma: inglês",
    "Language: Português": "Idioma: português",

    // ---------- the panel inside Steam
    "gamesync error": "erro do gamesync",
    "The gamesync service is not connected": "O serviço do gamesync não está conectado",
    "gamesync didn't answer": "O gamesync não respondeu",
    "Checking…": "Verificando…",
    "1 problem": "1 problema",
    "{n} problems": "{n} problemas",
    "1 thing needs a look": "1 coisa precisa de atenção",
    "{n} things need a look": "{n} coisas precisam de atenção",
    "Playing — will sync when the game closes": "Jogando — sincroniza quando o jogo fechar",
    "Everything is in sync": "Tudo sincronizado",
    "Downloading…": "Baixando…",
    "Uploading…": "Enviando…",
    "Working…": "Trabalhando…",
    "In sync · uploaded {w}": "Sincronizado · enviado {w}",
    "Syncs when you close the game": "Sincroniza quando você fechar o jogo",
    "gamesync: {s}": "gamesync: {s}",
    "Saves uploaded {w} from this PC": "Saves enviados {w} deste PC",
    "Saves uploaded {w} from {h}": "Saves enviados {w} de {h}",
    "Saves uploaded {w}": "Saves enviados {w}",
    "{a}/{b} achievements in the cloud copy": "{a}/{b} conquistas na cópia da nuvem",
    "Click for details": "Clique para ver detalhes",
    "Steam reviews: {l} ({n} reviews)": "Análises do Steam: {l} ({n} análises)",
    "How well it runs on Linux (ProtonDB)": "Quão bem roda no Linux (ProtonDB)",
    "How long players usually play it (SteamSpy)": "Quanto tempo os jogadores costumam jogar (SteamSpy)",
    "Couldn't load: {e}": "Não deu para carregar: {e}",
    "Median playtime of people who own it on Steam (SteamSpy estimate). Not the same as time to beat.":
      "Tempo de jogo mediano de quem tem o jogo no Steam (estimativa do SteamSpy). Não é o mesmo que tempo para zerar.",
    "{a} (this PC){b}": "{a} (este PC){b}",
    "Not tracked (earlier)": "Não registrado (antes)",
    "Easiest achievements left": "Conquistas mais fáceis que faltam",
    "{p} have it": "{p} têm",
    "Nothing more to show for this game yet.": "Nada mais para mostrar deste jogo ainda.",
    "{a}/{b} achievements": "{a}/{b} conquistas",
    "{h} played": "{h} jogadas",
    "Unlock": "Destravar",
    "Upload now": "Enviar agora",
    "Less ▴": "Menos ▴",
    "More ▾": "Mais ▾",
    "Syncs by itself when you close the game.": "Sincroniza sozinho quando você fechar o jogo.",
    "Can't reach gamesync": "Não dá para falar com o gamesync",
    "Check again": "Verificar de novo",
    "{e}. Is the gamesync service running?": "{e}. O serviço do gamesync está rodando?",
    "Loading your games…": "Carregando seus jogos…",
    "Open the dashboard and press Update now.": "Abra o painel e clique em Atualizar agora.",
    "Update with git pull in {d}.": "Atualize com git pull em {d}.",
    "Synced game": "Jogo sincronizado",
    "Synced games": "Jogos sincronizados",
    "No games are synced yet. Open the dashboard and press Set up on a game.":
      "Nenhum jogo sincronizado ainda. Abra o painel e clique em Configurar em um jogo.",
    "Checked {w}": "Verificado {w}",
    "Open dashboard": "Abrir painel",
    "Opening…": "Abrindo…",
    "Couldn't open the dashboard": "Não deu para abrir o painel",
    "Saves uploaded · {n} achievements · {s} s": "Saves enviados · {n} conquistas · {s} s",
    "Saves uploaded · {n} achievement · {s} s": "Saves enviados · {n} conquista · {s} s",
    "Saves already in the cloud · {n} achievements · {s} s": "Saves já na nuvem · {n} conquistas · {s} s",
    "Saves already in the cloud · {n} achievement · {s} s": "Saves já na nuvem · {n} conquista · {s} s",
    "{g}: cloud sync failed": "{g}: falha na sincronização com a nuvem",
    "Playing without sync. {e}": "Jogando sem sincronizar. {e}",
    "{g}: upload failed": "{g}: falha no envio",
    "Your saves are safe on this PC. {e}": "Seus saves estão seguros neste PC. {e}",
    "{g}: open on another PC": "{g}: aberto em outro PC",
    "{g}: cloud has newer saves": "{g}: a nuvem tem saves mais novos",
    // ---------- launch option tips (ProtonDB)
    "Launch options": "Opções de inicialização",
    "Launch option tips": "Dicas de opções de inicialização",
    "Install the game to see launch option tips.": "Instale o jogo para ver dicas de opções de inicialização.",
    "From": "Relatos do",
    "reports (ODbL) · tips from other players, not guarantees ·": "(ODbL) · dicas de outros jogadores, sem garantia ·",
    "Turn them on": "Ligar",
    "Launch option tips are off.": "As dicas de opções de inicialização estão desligadas.",
    "Getting ProtonDB's reports… This is a download of about 70 MB, once a month.":
      "Baixando os relatos do ProtonDB… São uns 70 MB, uma vez por mês.",
    "Couldn't download ProtonDB's reports. gamesync tries again in a few hours.":
      "Não deu para baixar os relatos do ProtonDB. O gamesync tenta de novo em algumas horas.",
    "No ProtonDB reports for this game from the last 2 years.": "Nenhum relato no ProtonDB sobre este jogo nos últimos 2 anos.",
    "What players with {g} use": "O que jogadores com {g} usam",
    "any GPU": "qualquer placa de vídeo",
    "{n} of {m} report say the game works · {k} of them changed the launch options":
      "{n} de {m} relato dizem que o jogo funciona · {k} deles mudaram as opções de inicialização",
    "{n} of {m} reports say the game works · {k} of them changed the launch options":
      "{n} de {m} relatos dizem que o jogo funciona · {k} deles mudaram as opções de inicialização",
    "Few reports from {g} players, so these come from all players.":
      "Poucos relatos de jogadores com {g}, então estas vêm de todos os jogadores.",
    "Players say anti-cheat blocks part of this game (often online play). Launch options can't fix that.":
      "Jogadores dizem que o anti-cheat bloqueia parte deste jogo (geralmente o online). Opções de inicialização não resolvem isso.",
    "You use another value now; this one replaces it.": "Você usa outro valor agora; este o substitui.",
    "Players disagree on this one: pick one value at most.": "Os jogadores não concordam nesta: escolha no máximo um valor.",
    "in use": "em uso",
    "{n} player": "{n} jogador",
    "{n} players": "{n} jogadores",
    "No launch options stand out: most players with {g} run it without changes.":
      "Nenhuma opção se destaca: a maioria dos jogadores com {g} joga sem mudanças.",
    "Now:": "Agora:",
    "After:": "Depois:",
    "Save Launch Options": "Salvar opções de inicialização",
    "Uncheck to take it out.": "Desmarque para tirar.",
    "That would also remove gamesync from the Launch Options": "Isso também tiraria o gamesync das opções de inicialização",
    "Change the Launch Options?": "Mudar as opções de inicialização?",
    "Change": "Mudar",
    "{g} will start with:\n{o}\n\nIf the game gets worse, uncheck the option here again.":
      "{g} vai iniciar com:\n{o}\n\nSe o jogo piorar, desmarque a opção aqui de novo.",
    "{g} will start with:\n{o}\n\nSteam closes and opens again to save them.\n\nIf the game gets worse, uncheck the option here again.":
      "{g} vai iniciar com:\n{o}\n\nO Steam fecha e abre de novo para salvar.\n\nSe o jogo piorar, desmarque a opção aqui de novo.",
    "closing Steam to change the Launch Options of {g}": "fechando o Steam para mudar as opções de inicialização de {g}",
    "Launch option tips turned on": "Dicas de opções de inicialização ligadas",
    "Launch option tips turned off": "Dicas de opções de inicialização desligadas",
    "Not a suggested option: {x}": "Não é uma opção sugerida: {x}",
    "Pick one value per setting": "Escolha um valor por configuração",
    "Needs a Wayland desktop": "Precisa de um desktop Wayland",
    "{x} isn't installed": "{x} não está instalado",
    // explanations (from the service)
    "Runs the game as a native Wayland window instead of through XWayland. Often smoother, and needed for HDR.":
      "Roda o jogo como janela Wayland nativa em vez de pelo XWayland. Costuma ser mais fluido e é necessário para HDR.",
    "Turns on HDR. Needs an HDR monitor with HDR on in your desktop, and usually PROTON_ENABLE_WAYLAND=1 too.":
      "Liga o HDR. Precisa de um monitor HDR com o HDR ligado no seu desktop, e geralmente PROTON_ENABLE_WAYLAND=1 também.",
    "Turns on HDR for DirectX 9-11 games. Needs an HDR monitor with HDR on in your desktop.":
      "Liga o HDR em jogos DirectX 9-11. Precisa de um monitor HDR com o HDR ligado no seu desktop.",
    "Uses the newest DLSS version instead of the one that came with the game.":
      "Usa a versão mais nova do DLSS em vez da que veio com o jogo.",
    "Lets the game see your NVIDIA card's extras: DLSS, Reflex, sometimes ray tracing.":
      "Deixa o jogo ver os extras da sua placa NVIDIA: DLSS, Reflex, às vezes ray tracing.",
    "Hides NVIDIA's extras from the game. Helps when a game crashes looking for them.":
      "Esconde os extras da NVIDIA do jogo. Ajuda quando o jogo trava procurando por eles.",
    "Makes the game think you have an AMD card. Fixes games that act up on NVIDIA.":
      "Faz o jogo achar que você tem uma placa AMD. Resolve jogos que dão problema na NVIDIA.",
    "Turns off a speed-up (esync). Can fix games that freeze or crash.":
      "Desliga uma otimização (esync). Pode resolver jogos que congelam ou fecham.",
    "Turns off a speed-up (fsync). Can fix games that freeze or crash.":
      "Desliga uma otimização (fsync). Pode resolver jogos que congelam ou fecham.",
    "Turns off a speed-up (ntsync). Can fix games that freeze or crash.":
      "Desliga uma otimização (ntsync). Pode resolver jogos que congelam ou fecham.",
    "Turns on ntsync, a newer way for the game to wait on Windows events. Can be faster.":
      "Liga o ntsync, um jeito mais novo de o jogo esperar eventos do Windows. Pode ser mais rápido.",
    "Uses the older OpenGL path instead of Vulkan. Slower; only for games that don't start otherwise.":
      "Usa o caminho antigo com OpenGL em vez de Vulkan. Mais lento; só para jogos que não abrem de outro jeito.",
    "Hides DirectX 11 from the game so it uses an older DirectX.": "Esconde o DirectX 11 do jogo para ele usar um DirectX mais antigo.",
    "Hides DirectX 10 from the game.": "Esconde o DirectX 10 do jogo.",
    "Hides DirectX 12 from the game so it uses DirectX 11.": "Esconde o DirectX 12 do jogo para ele usar o DirectX 11.",
    "Lets old 32-bit games use more memory. Fixes some out-of-memory crashes.":
      "Deixa jogos antigos de 32 bits usarem mais memória. Resolve alguns travamentos por falta de memória.",
    "Turns Xalia (controller help for menus) on or off.": "Liga ou desliga o Xalia (ajuda de controle nos menus).",
    "Lets the game see your AMD card's extras.": "Deixa o jogo ver os extras da sua placa AMD.",
    "AMD FSR upscaling when the game runs below your screen's resolution.":
      "Upscaling AMD FSR quando o jogo roda abaixo da resolução da sua tela.",
    "Tells the game how many CPU cores to see. Fixes games that break with many cores.":
      "Diz ao jogo quantos núcleos do processador ver. Resolve jogos que quebram com muitos núcleos.",
    "Makes the game load its own copy of some Windows files. Common for mods and some fixes.":
      "Faz o jogo carregar a própria cópia de alguns arquivos do Windows. Comum para mods e algumas correções.",
    "Turns off some graphics features in DirectX 12 games. A workaround for crashes or glitches with some drivers.":
      "Desliga alguns recursos gráficos em jogos DirectX 12. Contorna travamentos ou falhas gráficas com alguns drivers.",
    "Changes how DirectX 12 games run (VKD3D settings).": "Muda como jogos DirectX 12 rodam (configurações do VKD3D).",
    "Tells DirectX 12 games which feature level your card has.": "Diz aos jogos DirectX 12 qual nível de recursos sua placa tem.",
    "Compiles shaders in the background: less stutter, sometimes small glitches. Only works with Proton builds that support it.":
      "Compila shaders em segundo plano: menos engasgos, às vezes pequenas falhas. Só funciona em versões do Proton que suportam.",
    "Limits the frame rate in DirectX 9-11 games.": "Limita o FPS em jogos DirectX 9-11.",
    "Lets DirectX 9-11 games see your NVIDIA card's extras.": "Deixa jogos DirectX 9-11 verem os extras da sua placa NVIDIA.",
    "Shows the MangoHud overlay (FPS, temperatures).": "Mostra o overlay do MangoHud (FPS, temperaturas).",
    "Runs the game with GameMode: your PC switches to performance mode while you play.":
      "Roda o jogo com o GameMode: seu PC entra em modo desempenho enquanto você joga.",
    "Makes the game think it runs on a Steam Deck (other menus or settings).":
      "Faz o jogo achar que roda num Steam Deck (outros menus ou configurações).",
    "Keeps NVIDIA's shader cache from being trimmed: fewer stutters in big games.":
      "Impede que o cache de shaders da NVIDIA seja cortado: menos engasgos em jogos grandes.",
    "Gives NVIDIA's shader cache more room: fewer stutters in big games.":
      "Dá mais espaço ao cache de shaders da NVIDIA: menos engasgos em jogos grandes.",
    "Turns on test features in the AMD driver.": "Liga recursos de teste no driver da AMD.",
    "Uses AMD FSR 4 upscaling instead of the game's older FSR. Needs an RX 9000 card.":
      "Usa o upscaling AMD FSR 4 em vez do FSR mais antigo do jogo. Precisa de uma placa RX 9000.",
    "Shows which DLSS version the game uses, in a corner of the screen.":
      "Mostra no canto da tela qual versão do DLSS o jogo usa.",
    "Your GPU: {x}": "Sua placa de vídeo: {x}",
    "Few reports from {g} players, so these come from all {v} players.":
      "Poucos relatos de jogadores com {g}, então estas vêm de todos os jogadores com {v}.",
    "NVIDIA GTX and older": "NVIDIA GTX e mais antigas",
    "older AMD": "AMD mais antigas",
    "Uses AMD FSR 4 upscaling on RX 7000 cards.": "Usa o upscaling AMD FSR 4 em placas RX 7000.",
    "Uses the newest Intel XeSS upscaling version.": "Usa a versão mais nova do upscaling Intel XeSS.",
    "Changes how DirectX 12 games use graphics memory. Fixes crashes in some new games.":
      "Muda como jogos DirectX 12 usam a memória de vídeo. Resolve travamentos em alguns jogos novos.",
    "Keeps a shader cache just for this game: fewer stutters the next time.":
      "Mantém um cache de shaders só para este jogo: menos engasgos da próxima vez.",
    "Makes sure the game sees your NVIDIA card as NVIDIA (needed for DLSS in some games).":
      "Garante que o jogo veja sua placa NVIDIA como NVIDIA (necessário para DLSS em alguns jogos).",
    "Uses Proton's Easy Anti-Cheat support.": "Usa o suporte do Proton ao Easy Anti-Cheat.",
    "Uses SDL for controllers instead of Steam Input's default path. Fixes some controller problems.":
      "Usa SDL para controles em vez do caminho padrão do Steam Input. Resolve alguns problemas de controle.",
    "Turns on an HDR helper layer for Vulkan. Only works if that layer (vk-hdr-layer) is installed.":
      "Liga uma camada de ajuda para HDR no Vulkan. Só funciona se essa camada (vk-hdr-layer) estiver instalada.",
    "AMD Anti-Lag: less input delay.": "AMD Anti-Lag: menos atraso nos comandos.",
    "Picks the NVIDIA card on laptops that also have a built-in GPU.": "Escolhe a placa NVIDIA em notebooks que também têm vídeo integrado.",
    "Runs the game on the NVIDIA card on laptops that also have a built-in GPU.":
      "Roda o jogo na placa NVIDIA em notebooks que também têm vídeo integrado.",
    "Picks how the game opens its window (x11 or wayland).": "Escolhe como o jogo abre a janela (x11 ou wayland).",
    "Starts the game in DirectX 11 mode.": "Inicia o jogo no modo DirectX 11.",
    "Starts the game in DirectX 12 mode.": "Inicia o jogo no modo DirectX 12.",
    "Starts the game with its Vulkan renderer.": "Inicia o jogo com o renderizador Vulkan.",
    "Skips the intro videos.": "Pula os vídeos de abertura.",
    "Turns off the game's own controller support.": "Desliga o suporte a controle do próprio jogo.",
    "Lets the game use all CPU cores (older Unreal Engine games).": "Deixa o jogo usar todos os núcleos do processador (jogos Unreal Engine antigos).",
    "Starts the game in full screen.": "Inicia o jogo em tela cheia.",
    "Starts the game in a window.": "Inicia o jogo em janela.",
    "Asks for high CPU priority (does little on Linux).": "Pede prioridade alta no processador (faz pouco no Linux).",
    "Skips the game's launcher window.": "Pula a janela do launcher do jogo.",
    "Skips the start screen.": "Pula a tela inicial.",
    "An option for the game itself.": "Uma opção do próprio jogo.",
    "A Proton setting.": "Uma configuração do Proton.",
    "A setting for DirectX 9-11 games (DXVK).": "Uma configuração para jogos DirectX 9-11 (DXVK).",
    "A setting for DirectX 12 games (VKD3D).": "Uma configuração para jogos DirectX 12 (VKD3D).",
    "A Wine setting.": "Uma configuração do Wine.",
    "An AMD driver setting.": "Uma configuração do driver da AMD.",
    "An NVIDIA driver setting.": "Uma configuração do driver da NVIDIA.",
    "A MangoHud overlay setting.": "Uma configuração do overlay MangoHud.",
    "A setting players used.": "Uma configuração que jogadores usaram.",

    // ---------- v0.24: Hydra Launcher's copy of a game
    "this PC (Hydra)": "este PC (Hydra)",
    "{host} (Hydra)": "{host} (Hydra)",
    "Hydra hasn't set it up here yet": "O Hydra ainda não preparou o jogo aqui",
    "Playing in Hydra": "Jogando no Hydra",
    "Hydra gets the newer saves in a moment": "O Hydra recebe os saves mais novos em instantes",
    "Hydra's copy": "Cópia do Hydra",
    "Hydra's copy is synced too": "A cópia do Hydra também é sincronizada",
    "Sync Hydra's copy too": "Sincronizar a cópia do Hydra também",
    "Sync Hydra's copy too?": "Sincronizar a cópia do Hydra também?",
    "gamesync keeps the copy of this game in Hydra Launcher in step with Steam's and your other PCs: it gets the newest saves and achievements while the game is closed, and what you do in Hydra is uploaded when you close it. If both have different progress, gamesync asks which to keep (the other is kept as a backup).":
      "O gamesync mantém a cópia deste jogo no Hydra Launcher igual à da Steam e à dos seus outros PCs: ela recebe os saves e conquistas mais novos enquanto o jogo está fechado, e o que você faz no Hydra é enviado quando você fecha o jogo. Se os dois tiverem progresso diferente, o gamesync pergunta qual manter (o outro vira backup).",
    "Hydra Launcher has this game too, not synced yet.": "O Hydra Launcher também tem este jogo, ainda não sincronizado.",
    "The game is running in Hydra": "O jogo está aberto no Hydra",
    "Start the game once in Hydra first": "Abra o jogo uma vez no Hydra primeiro",
    "Stop syncing Hydra's copy": "Parar de sincronizar a cópia do Hydra",
    "Stop syncing Hydra's copy?": "Parar de sincronizar a cópia do Hydra?",
    "Nothing is deleted: Hydra's saves and the cloud stay as they are. gamesync just stops keeping Hydra's copy in step on this PC.":
      "Nada é apagado: os saves do Hydra e a nuvem ficam como estão. O gamesync só para de manter a cópia do Hydra igual neste PC.",
    "Saves:": "Saves:",
    "none yet": "nenhum ainda",
    "Achievements in Hydra:": "Conquistas no Hydra:",
    "Last saw:": "Viu por último:",
    "Download into Hydra's copy?": "Baixar para a cópia do Hydra?",
    "Hydra's copy has save changes that are not in the cloud. They are backed up on this PC first, then replaced by the cloud saves.":
      "A cópia do Hydra tem mudanças nos saves que não estão na nuvem. Elas ganham um backup neste PC primeiro, depois são trocadas pelos saves da nuvem.",
    "Sync": "Sincronizar",
    "Games in Hydra": "Jogos no Hydra",
    "Not synced yet. Sync keeps Hydra's copy in step with Steam's and your other PCs.":
      "Ainda não sincronizados. Sincronizar mantém a cópia do Hydra igual à da Steam e à dos seus outros PCs.",
    "Other save folders · in Hydra": "Outras pastas de saves · no Hydra",
    "gamesync uploads it now and keeps it in step on all your PCs, with backups like your other saves. It must be inside this game's folder in Hydra (its Wine prefix).":
      "O gamesync envia agora e mantém igual em todos os seus PCs, com backups como os outros saves. Ela precisa estar dentro da pasta deste jogo no Hydra (o prefixo do Wine).",
    "The saves changed in {here} and in {there} since the last sync. Pick one. The other one is kept as a backup in the cloud, so you can go back.":
      "Os saves mudaram nos dois lados ({here} e {there}) desde a última sincronização. Escolha um. O outro vira backup na nuvem, então dá pra voltar.",
    "The saves changed in {here} and in {there} since the last sync. Keep one; the other is kept as a backup in the cloud.":
      "Os saves mudaram nos dois lados ({here} e {there}) desde a última sincronização. Fique com um; o outro vira backup na nuvem.",
    "The game is waiting for your choice. The saves changed in {here} and in {there} since the last sync. Keep one; the other is kept as a backup in the cloud.":
      "O jogo está esperando a sua escolha. Os saves mudaram nos dois lados ({here} e {there}) desde a última sincronização. Fique com um; o outro vira backup na nuvem.",
    "Use the saves from {x}": "Usar os saves de: {x}",
    "Keep the saves from {x}": "Manter os saves de: {x}",
    "{name}: the saves changed in {here} and in {there}": "{name}: os saves mudaram nos dois lados ({here} e {there})",
    "Saves changed in {here} and in {there}: waiting for your choice": "Os saves mudaram nos dois lados ({here} e {there}): esperando a sua escolha",
    "Saves changed in {here} and in {there}: nothing uploaded until you choose": "Os saves mudaram nos dois lados ({here} e {there}): nada é enviado até você escolher",
    "Kept the saves from {x}; {y}'s are kept as a backup": "Ficou com os saves de {x}; os de {y} viraram backup",
    "Kept {x}'s saves; the ones from {y} are kept as a backup": "Ficou com os saves de {x}; os de {y} viraram backup",
    "Upload failed ({x}): {y}": "O envio falhou ({x}): {y}",
    "Hydra's copy is synced on this PC now": "A cópia do Hydra agora é sincronizada neste PC",
    "Hydra's copy is no longer synced on this PC (nothing was deleted)": "A cópia do Hydra não é mais sincronizada neste PC (nada foi apagado)",
    "Hydra's copy has other saves than the cloud: choose which to keep": "A cópia do Hydra tem saves diferentes dos da nuvem: escolha qual manter",
    "no saves in Hydra's copy yet; they are uploaded after you play": "ainda não há saves na cópia do Hydra; eles são enviados depois que você jogar",
    "{n} achievement from the cloud added to Hydra's copy": "{n} conquista da nuvem adicionada à cópia do Hydra",
    "{n} achievements from the cloud added to Hydra's copy": "{n} conquistas da nuvem adicionadas à cópia do Hydra",
    "Hydra hasn't set this game up on this PC yet: start it once in Hydra": "O Hydra ainda não preparou este jogo neste PC: abra o jogo uma vez no Hydra",
    "Hydra hasn't set this game up on this PC yet (start it once in Hydra)": "O Hydra ainda não preparou este jogo neste PC (abra o jogo uma vez no Hydra)",
    "{x}'s saves are kept as a backup in the cloud": "os saves de {x} viraram backup na nuvem",
    "the cloud saves from {x} are kept as a backup": "os saves da nuvem de {x} viraram backup",
    "Kept this PC's saves; the ones from {y} are kept as a backup": "Ficou com os saves deste PC; os de {y} viraram backup",
    "Kept the saves from {x}; this PC's are kept as a backup": "Ficou com os saves de {x}; os deste PC viraram backup",
    "this PC's saves are kept as a backup in the cloud": "os saves deste PC viraram backup na nuvem",
    // v0.24: Hydra's playtime
    "In Hydra's library, not installed in Hydra on this PC.": "Na biblioteca do Hydra, mas não instalado no Hydra neste PC.",
    "Playtime in Hydra:": "Tempo de jogo no Hydra:",
    "· gamesync:": "· gamesync:",
    "Send to Hydra": "Enviar para o Hydra",
    "Bring to gamesync": "Trazer para o gamesync",
    "Same in both": "Igual nos dois",
    "Close Hydra first": "Feche o Hydra primeiro",
    "Close Hydra to change it.": "Feche o Hydra para mudar.",
    "Close Hydra to see its playtime": "Feche o Hydra para ver o tempo de jogo dele",
    "Send the playtime to Hydra?": "Enviar o tempo de jogo para o Hydra?",
    "Bring Hydra's playtime?": "Trazer o tempo de jogo do Hydra?",
    "Hydra's library shows {a} for this game. gamesync writes {b} there (Steam's and the cloud's). Hydra has to be closed; its library is backed up first.":
      "A biblioteca do Hydra mostra {a} para este jogo. O gamesync grava {b} lá (o da Steam e da nuvem). O Hydra precisa estar fechado; a biblioteca dele ganha um backup antes.",
    "The cloud gets {a} from Hydra (now {b}). Then \"Fix in Steam\" puts it in Steam too.":
      "A nuvem recebe {a} do Hydra (agora {b}). Depois, \"Corrigir na Steam\" leva para a Steam também.",
    "Hydra's playtime {a} -> {b}": "Tempo de jogo do Hydra {a} -> {b}",
    "Hydra's playtime set: {a} -> {b}": "Tempo de jogo do Hydra alterado: {a} -> {b}",
    "playtime from Hydra {a} -> {b}": "tempo de jogo do Hydra {a} -> {b}",
    "Playtime from Hydra: {a} -> {b}": "Tempo de jogo vindo do Hydra: {a} -> {b}",
    "Hydra's playtime is already up to date ({x})": "O tempo de jogo do Hydra já está em dia ({x})",
    "the cloud already has Hydra's playtime ({x})": "a nuvem já tem o tempo de jogo do Hydra ({x})",
    "This game isn't in Hydra's library": "Este jogo não está na biblioteca do Hydra",
    "Hydra's library wasn't found on this PC": "A biblioteca do Hydra não foi encontrada neste PC",
    "Hydra's playtime needs Node.js: install the \"nodejs\" package": "O tempo de jogo do Hydra precisa do Node.js: instale o pacote \"nodejs\"",
    "Close Hydra first: it keeps its library locked while it's open": "Feche o Hydra primeiro: ele trava a biblioteca enquanto está aberto",
    "Couldn't read Hydra's library": "Não deu para ler a biblioteca do Hydra",
    "Couldn't read Hydra's library: {x}": "Não deu para ler a biblioteca do Hydra: {x}"
  };

  var LANGS = { pt: PT };
  var compiled = {};

  function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }

  // keys with {parts} become patterns; the ones with the most fixed text are tried first
  function patterns(lang) {
    if (compiled[lang]) return compiled[lang];
    var dict = LANGS[lang], list = [];
    Object.keys(dict).forEach(function (key) {
      if (key.indexOf("{") < 0) return;
      var names = [], re = "^", last = 0, m, fixed = 0, rx = /\{(\w+)\}/g;
      while ((m = rx.exec(key))) {
        // {n} and {m} are always numbers (1, 2.5, 48k), so "Since 25 min ago" can't match "{n} min ago"
        re += escapeRe(key.slice(last, m.index)) + (m[1] === "n" || m[1] === "m" ? "([\\d.,]+[kM]?)" : "([\\s\\S]+?)");
        fixed += m.index - last;
        names.push(m[1]);
        last = rx.lastIndex;
      }
      re += escapeRe(key.slice(last)) + "$";
      fixed += key.length - last;
      list.push({ re: new RegExp(re), names: names, out: dict[key], fixed: fixed });
    });
    list.sort(function (a, b) { return b.fixed - a.fixed; });
    compiled[lang] = list;
    return list;
  }

  function lookup(lang, core, depth) {
    var dict = LANGS[lang];
    if (Object.prototype.hasOwnProperty.call(dict, core)) return dict[core];
    var list = patterns(lang);
    for (var i = 0; i < list.length; i++) {
      var p = list[i], m = p.re.exec(core);
      if (!m) continue;
      var vals = {};
      for (var j = 0; j < p.names.length; j++) vals[p.names[j]] = translate(lang, m[j + 1], depth + 1);
      return p.out.replace(/\{(\w+)\}/g, function (all, n) { return vals[n] != null ? vals[n] : all; });
    }
    return null;
  }

  function translate(lang, s, depth) {
    if (!LANGS[lang] || typeof s !== "string" || !s || (depth || 0) > 4) return s;
    var m = /^(\s*)([\s\S]*?)(\s*)$/.exec(s), core = m[2];
    if (!core) return s;
    var out = lookup(lang, core, depth || 0);
    if (out == null && /^[A-Z]/.test(core)) {   // "Uploaded saves (rev 7)": the service's lines, capitalised
      out = lookup(lang, core.charAt(0).toLowerCase() + core.slice(1), depth || 0);
      if (out != null) out = out.charAt(0).toUpperCase() + out.slice(1);
    }
    return out == null ? s : m[1] + out + m[3];
  }

  // "auto" follows the browser (or Steam's) language
  function pick(pref) {
    if (pref === "en" || pref === "pt") return pref;
    var nav = String((root.navigator && root.navigator.language) || "").toLowerCase();
    return nav.indexOf("pt") === 0 ? "pt" : "en";
  }

  root.gsI18n = {
    pick: pick,
    t: function (lang, s) { return translate(lang, s, 0); },
    locale: function (lang) { return lang === "pt" ? "pt-BR" : undefined; },
    choices: [["en", "English"], ["pt", "Português"]]
  };
})(window);
