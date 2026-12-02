// Controla la navegación, las pistas, las recetas y el progreso local.

const profileScreen = document.querySelector("#profile-screen");
const selectScreen = document.querySelector("#select-screen");
const gameScreen = document.querySelector("#game-screen");
const profileForm = document.querySelector("#profile-form");
const nicknameInput = document.querySelector("#nickname");
const profileStatus = document.querySelector("#profile-status");
const playerCard = document.querySelector("#player-card");
const playerAvatar = document.querySelector("#player-avatar");
const avatarFallback = document.querySelector("#avatar-fallback");
const playerName = document.querySelector("#player-name");
const profileNote = document.querySelector("#profile-note");
const modeCards = [...document.querySelectorAll(".mode-card")];
const difficultyInputs = [...document.querySelectorAll('input[name="difficulty"]')];
const statusMessage = document.querySelector("#status-message");
const attemptCounter = document.querySelector("#attempt-count");
const wordGame = document.querySelector("#word-game");
const recipeGame = document.querySelector("#recipe-game");
const guessInput = document.querySelector("#guess-input");
const suggestions = document.querySelector("#suggestions");
const board = document.querySelector("#guess-board");
const recipeProgress = document.querySelector("#recipe-progress");
const ingredientPalette = document.querySelector("#ingredient-palette");
const craftingGrid = document.querySelector("#crafting-grid");
const recipeResult = document.querySelector("#recipe-result");
const silhouetteToggle = document.querySelector("#silhouette-toggle");
const silhouetteBoard = document.querySelector("#silhouette-board");
const eggCollection = document.querySelector("#egg-collection");
const labels = {
  category: "Categoría",
  craftable: "Se puede fabricar",
  recipe_ingredient_count: "Tipos de ingrediente",
  material: "Material",
  hardness: "Dureza",
  resistance: "Resistencia",
  stack: "Tamaño de pila",
  diggable: "Minable",
  durability: "Durabilidad",
  version: "Versión",
  obtained_by: "Obtención",
  food_hunger: "Hambre",
  food_saturation: "Saturación",
  recipe_ingredients: "Ingredientes",
  recipe_output_count: "Cantidad por crafteo",
  health: "Vida",
  damage: "Ataque base",
  armor: "Armadura",
  height: "Altura",
  biomes: "Biomas",
  dimensions: "Dimensiones",
};
const modeNames = {
  block: "Bloques",
  item: "Objetos",
  mob: "Criaturas",
  crafting: "Crafteo",
  recipe: "Descubre la receta",
};

let activeNickname = "";
let selectedMode = "block";
let selectedDifficulty = "normal";
let activeDatasetVersion = "26.1";
let gameState = null;
let recipeChallenge = null;
let recipeState = null;
let selectedIngredient = null;
let foundEggIds = [];
let stateRecoveryNotice = "";
let debounceTimer = null;
let soundEnabled = localStorage.getItem("minecraftdle-sound") === "true";
let colorblindEnabled = localStorage.getItem("minecraftdle-colorblind") === "true";

document.querySelector("#sound-toggle").checked = soundEnabled;
document.querySelector("#colorblind-toggle").checked = colorblindEnabled;
document.body.dataset.colorblind = String(colorblindEnabled);
nicknameInput.value = localStorage.getItem("minecraftdle-nickname") || "";

// Construye una ruta relativa al prefijo común de la API.
function crearUrlApi(path) {
  return `/api/v1/${path}`;
}

// Solicita JSON y convierte respuestas HTTP fallidas en errores visibles.
async function solicitarJson(path, options = {}) {
  const response = await fetch(crearUrlApi(path), {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new Error("El servidor devolvió una respuesta inválida.");
  }
  if (!response.ok) {
    const detail = payload.detail || Object.values(payload)[0];
    const message = Array.isArray(detail) ? detail.join(" ") : detail;
    throw new Error(message || "No se pudo completar la solicitud.");
  }
  return payload;
}

// Deja visible solo la pantalla elegida.
function mostrarPantalla(screen) {
  profileScreen.hidden = screen !== profileScreen;
  selectScreen.hidden = screen !== selectScreen;
  gameScreen.hidden = screen !== gameScreen;
  window.scrollTo({ top: 0, behavior: "smooth" });
}

// Publica el error en el estado accesible del juego.
function mostrarError(error) {
  statusMessage.textContent = error.message;
  statusMessage.classList.add("error");
}

// Actualiza el nombre, el avatar y la nota del perfil.
function actualizarAvatarPerfil(profile, note = "Nickname guardado localmente") {
  playerName.textContent = profile.nickname;
  profileNote.textContent = note;
  avatarFallback.textContent = profile.nickname.slice(0, 1).toUpperCase();
  playerAvatar.hidden = true;
  playerAvatar.removeAttribute("src");
  if (profile.avatar_url) {
    playerAvatar.src = profile.avatar_url;
    playerAvatar.alt = `Avatar de ${profile.nickname}`;
    playerAvatar.hidden = false;
    playerAvatar.onerror = () => {
      playerAvatar.hidden = true;
      avatarFallback.hidden = false;
      profileNote.textContent = "Avatar genérico · no se pudo cargar la skin.";
    };
    avatarFallback.hidden = true;
  } else {
    avatarFallback.hidden = false;
  }
  playerCard.hidden = false;
}

// Selecciona el modo y adapta las descripciones de dificultad.
function seleccionarModo(mode) {
  selectedMode = mode;
  modeCards.forEach((card) => {
    const isSelected = card.dataset.mode === mode;
    card.classList.toggle("selected", isSelected);
    card.setAttribute("aria-pressed", String(isSelected));
  });
  actualizarDescripcionesDificultad();
}

// Muestra límites correctos para el modo activo.
function actualizarDescripcionesDificultad() {
  const isRecipeMode = selectedMode === "recipe";
  document.querySelector("#normal-description").textContent = isRecipeMode
    ? "18–32 recetas por descubrir"
    : "Sin límite de intentos";
  document.querySelector("#hard-description").textContent = isRecipeMode
    ? "32–36 recetas por descubrir"
    : "Máximo 6 intentos";
}

actualizarDescripcionesDificultad();

// Sincroniza la dificultad elegida con sus controles visuales.
function seleccionarDificultad(difficulty) {
  selectedDifficulty = difficulty;
  difficultyInputs.forEach((input) => {
    const label = input.closest(".difficulty-option");
    const isSelected = input.value === difficulty;
    input.checked = isSelected;
    label.classList.toggle("selected", isSelected);
  });
}

// Aísla el progreso local por jugador, fecha, modo, dificultad y versión.
function crearClaveEstado(day, mode, difficulty, version = activeDatasetVersion) {
  const nicknameKey = encodeURIComponent(activeNickname.toLocaleLowerCase());
  return `minecraftdle:v2:${nicknameKey}:${day}:${mode}:${difficulty}:${version}`;
}

// Recupera el progreso solo si su estructura y valores siguen siendo válidos.
function leerEstadoGuardado(key, initialState, isValid) {
  stateRecoveryNotice = "";
  let serialized;
  try {
    serialized = localStorage.getItem(key);
  } catch {
    stateRecoveryNotice = "El navegador no permitió leer la partida guardada; iniciaremos una nueva.";
    return initialState;
  }
  if (!serialized) return initialState;

  let saved;
  try {
    saved = JSON.parse(serialized);
  } catch {
    saved = null;
  }
  if (
    !saved
    || typeof saved !== "object"
    || Array.isArray(saved)
    || !isValid(saved)
  ) {
    stateRecoveryNotice = "La partida guardada estaba dañada o desactualizada; iniciaremos una nueva.";
    try {
      localStorage.removeItem(key);
    } catch {
      stateRecoveryNotice += " No se pudo borrar el dato anterior.";
    }
    return initialState;
  }
  return { ...initialState, ...saved };
}

// Informa si un estado local dañado fue descartado.
function mostrarAvisoRecuperacion() {
  if (!stateRecoveryNotice) return;
  statusMessage.textContent = stateRecoveryNotice;
  statusMessage.classList.add("error");
  stateRecoveryNotice = "";
}

// Guarda el progreso en el navegador y muestra errores de almacenamiento.
function guardarEstado(key, state) {
  try {
    localStorage.setItem(key, JSON.stringify(state));
  } catch {
    statusMessage.textContent = "No se pudo guardar el progreso en este navegador.";
    statusMessage.classList.add("error");
  }
}

// Elige el proveedor visual según el tipo de elemento.
function crearUrlImagen(mode, id, version = activeDatasetVersion) {
  if (mode === "mob") {
    return `https://mc-api.bisai.dev/v1/mobs/${encodeURIComponent(id)}/image.png?size=80`;
  }
  return `https://assets.rendermite.dev/icons/${version}/items/minecraft/${encodeURIComponent(id)}.webp`;
}

// Crea una imagen remota que no bloquea la interfaz si falla.
function crearImagen(src, alt, className = "item-icon") {
  const image = document.createElement("img");
  image.src = src;
  image.alt = alt;
  image.className = className;
  image.loading = "lazy";
  image.onerror = () => image.remove();
  return image;
}

// Sustituye los símbolos de los modos por sus iconos disponibles.
function mostrarIconosModo() {
  document.querySelectorAll(".mode-icon[data-icon-id]").forEach((icon) => {
    const fallback = document.createElement("span");
    fallback.textContent = icon.textContent;
    const mode = icon.dataset.iconMode || "item";
    const image = crearImagen(crearUrlImagen(mode, icon.dataset.iconId), "", "mode-image");
    image.addEventListener("load", () => {
      fallback.hidden = true;
    });
    icon.replaceChildren(fallback, image);
  });
}

// Convierte valores del catálogo a texto legible.
function mostrarValor(value) {
  if (Array.isArray(value)) return value.length ? value.join(", ") : "Ninguno";
  if (typeof value === "boolean") return value ? "Sí" : "No";
  if (typeof value === "object" && value !== null) return JSON.stringify(value);
  return value ?? "—";
}

// Representa una pista con texto accesible y dirección numérica.
function crearCeldaPista(field) {
  const cell = document.createElement("div");
  cell.className = `feedback-cell ${field.status}`;
  const statusLabels = {
    green: "coincidencia exacta",
    yellow: "coincidencia parcial",
    red: "sin coincidencia",
    unknown: "sin dato verificable",
  };
  const attributeLabel = labels[field.attribute] || field.attribute;
  cell.setAttribute(
    "aria-label",
    `${attributeLabel}: ${statusLabels[field.status]}`,
  );
  const title = document.createElement("strong");
  title.textContent = attributeLabel;
  const value = document.createElement("span");
  value.textContent = field.status === "unknown"
    ? "Sin dato"
    : `${mostrarValor(field.guess_value)}${field.direction === "up" ? " ↑" : field.direction === "down" ? " ↓" : ""}`;
  if (Array.isArray(field.guess_value)) value.title = field.guess_value.join(", ");
  cell.append(title, value);
  return cell;
}

// Añade al tablero un intento y sus atributos comparados.
function mostrarIntento(guess, mode) {
  const row = document.createElement("div");
  row.className = "guess-row-card";
  const name = document.createElement("div");
  name.className = "guess-name";
  if (guess.id) name.append(crearImagen(crearUrlImagen(mode, guess.id), ""));
  const label = document.createElement("span");
  label.textContent = guess.guessed_name || guess.name;
  name.append(label);
  row.append(name);
  guess.feedback.forEach((field) => row.append(crearCeldaPista(field)));
  board.prepend(row);
}

// Redibuja intentos, contador y estado del reto de adivinanza.
function actualizarPartidaAdivinanza() {
  board.replaceChildren();
  gameState.guesses.forEach((guess) => mostrarIntento(guess, selectedMode));
  attemptCounter.textContent = selectedDifficulty === "hard"
    ? `${gameState.guesses.length}/6 intentos`
    : `${gameState.guesses.length} intentos`;
  if (gameState.result) {
    document.querySelector("#game-controls").hidden = true;
    statusMessage.textContent = gameState.result.solved
      ? `¡Correcto! La respuesta era ${gameState.result.answer.name}.`
      : `Reto terminado. La respuesta era ${gameState.result.answer.name}.`;
  } else {
    document.querySelector("#game-controls").hidden = false;
    statusMessage.textContent = selectedDifficulty === "hard"
      ? "Máximo 6 intentos. Las pistas comparan atributos verificables."
      : "Intentos ilimitados. Las pistas comparan atributos verificables.";
  }
}

// Carga los límites diarios y reanuda el progreso local válido.
async function cargarRetoAdivinanza() {
  const payload = await solicitarJson(`daily/${selectedMode}/${selectedDifficulty}/`);
  activeDatasetVersion = payload.dataset_version;
  const key = crearClaveEstado(
    payload.day,
    selectedMode,
    selectedDifficulty,
    payload.dataset_version,
  );
  gameState = leerEstadoGuardado(
    key,
    { guesses: [], result: null },
    (saved) => (
      Array.isArray(saved.guesses)
      && saved.guesses.length <= payload.candidate_count
      && (selectedDifficulty !== "hard" || saved.guesses.length <= 6)
      && saved.guesses.every((guess) => (
        guess
        && typeof guess.id === "string"
        && typeof guess.guessed_name === "string"
        && Array.isArray(guess.feedback)
      ))
      && new Set(saved.guesses.map((guess) => guess.id)).size === saved.guesses.length
      && (
        saved.result === null
        || (
          saved.result
          && typeof saved.result.solved === "boolean"
          && saved.result.answer
          && typeof saved.result.answer.id === "string"
          && typeof saved.result.answer.name === "string"
        )
      )
    ),
  );
  gameState.storageKey = key;
  document.querySelector("#challenge-date").textContent =
    `RETO ${payload.day} · MINECRAFT ${payload.dataset_version}`;
  document.querySelector("#challenge-title").textContent = modeNames[selectedMode];
  document.querySelector("#guess-prompt").textContent =
    selectedMode === "crafting"
      ? "Adivina el objeto que produce la receta"
      : `Busca en el catálogo de ${modeNames[selectedMode].toLowerCase()}`;
  attemptCounter.textContent = `${gameState.guesses.length}${payload.max_attempts ? "/6" : ""} intentos`;
  wordGame.hidden = false;
  recipeGame.hidden = true;
  actualizarPartidaAdivinanza();
  mostrarAvisoRecuperacion();
}

// Comprueba si el jugador ya intentó esta respuesta hoy.
function candidatoYaUsado(id) {
  return gameState.guesses.some((guess) => guess.id === id);
}

// Busca sugerencias y excluye las respuestas ya usadas.
async function buscarCandidatos() {
  const searchText = guessInput.value.trim();
  if (
    selectedMode === "recipe"
    || searchText.length < 2
    || !gameState
    || gameState.result
  ) {
    suggestions.replaceChildren();
    return;
  }
  const currentMode = selectedMode;
  try {
    const query = new URLSearchParams({ q: searchText });
    const payload = await solicitarJson(`candidates/${currentMode}/?${query}`);
    if (guessInput.value.trim() !== searchText || selectedMode !== currentMode) return;
    suggestions.replaceChildren();
    payload.results
      .filter((candidate) => !candidatoYaUsado(candidate.id))
      .forEach((candidate) => {
        const option = document.createElement("button");
        option.type = "button";
        option.className = "suggestion";
        option.setAttribute("role", "option");
        option.dataset.id = candidate.id;
        option.append(crearImagen(crearUrlImagen(currentMode, candidate.id), ""));
        const name = document.createElement("span");
        name.textContent = candidate.name;
        option.append(name);
        option.addEventListener("click", () => enviarIntento(candidate));
        suggestions.append(option);
      });
    if (!suggestions.childElementCount) {
      const empty = document.createElement("small");
      empty.textContent = "No hay opciones nuevas con ese texto.";
      suggestions.append(empty);
    }
  } catch (error) {
    mostrarError(error);
  }
}

// Envía una respuesta, actualiza el tablero y guarda el resultado local.
async function enviarIntento(candidate) {
  if (!gameState || candidatoYaUsado(candidate.id) || gameState.result) return;
  suggestions.replaceChildren();
  guessInput.value = "";
  const attemptNumber = gameState.guesses.length + 1;
  try {
    const result = await solicitarJson(`guess/${selectedMode}/${selectedDifficulty}/`, {
      method: "POST",
      body: JSON.stringify({
        guess_id: candidate.id,
        attempt_number: attemptNumber,
      }),
    });
    gameState.guesses.push({
      id: result.guess.id,
      guessed_name: result.guess.name,
      feedback: result.feedback,
    });
    if (result.game_over) {
      gameState.result = {
        solved: result.solved,
        answer: result.answer,
      };
    }
    guardarEstado(gameState.storageKey, gameState);
    statusMessage.classList.remove("error");
    actualizarPartidaAdivinanza();
    if (result.game_over) {
      reproducirSonido(result.solved);
    } else {
      guessInput.focus();
    }
  } catch (error) {
    mostrarError(error);
  }
}

// Construye los ingredientes disponibles para el reto diario.
function mostrarPaletaIngredientes() {
  ingredientPalette.replaceChildren();
  recipeChallenge.ingredients.forEach((ingredient) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ingredient-item";
    button.draggable = true;
    button.dataset.id = ingredient.id;
    button.setAttribute("aria-label", ingredient.name);
    button.append(crearImagen(ingredient.image_url, ""));
    const name = document.createElement("span");
    name.textContent = ingredient.name;
    button.append(name);
    button.addEventListener("click", () => {
      selectedIngredient = ingredient.id;
      document.querySelectorAll(".ingredient-item").forEach((item) => {
        item.classList.toggle("selected", item.dataset.id === selectedIngredient);
      });
      statusMessage.textContent = `${ingredient.name} seleccionado. Elige una casilla de la mesa.`;
    });
    button.addEventListener("dragstart", (event) => {
      event.dataTransfer.setData("text/plain", ingredient.id);
      event.dataTransfer.effectAllowed = "copy";
    });
    ingredientPalette.append(button);
  });
}

// Dibuja la cuadrícula y conecta sus casillas con selección y arrastre.
function mostrarMesaCrafteo() {
  craftingGrid.replaceChildren();
  recipeState.grid.forEach((ingredientId, index) => {
    const cell = document.createElement("button");
    cell.type = "button";
    cell.className = "crafting-slot";
    cell.setAttribute("aria-label", `Casilla ${index + 1}`);
    if (ingredientId) {
      const ingredient = recipeChallenge.ingredients.find((item) => item.id === ingredientId);
      if (ingredient) {
        cell.append(crearImagen(ingredient.image_url, ingredient.name));
        cell.title = ingredient.name;
      }
    } else {
      cell.textContent = "+";
    }
    cell.addEventListener("click", () => {
      recipeState.grid[index] = selectedIngredient;
      guardarEstado(recipeState.storageKey, recipeState);
      mostrarMesaCrafteo();
    });
    cell.addEventListener("dragover", (event) => {
      event.preventDefault();
      event.dataTransfer.dropEffect = "copy";
    });
    cell.addEventListener("drop", (event) => {
      event.preventDefault();
      const ingredientId = event.dataTransfer.getData("text/plain");
      if (!recipeChallenge.ingredients.some((item) => item.id === ingredientId)) return;
      recipeState.grid[index] = ingredientId;
      guardarEstado(recipeState.storageKey, recipeState);
      mostrarMesaCrafteo();
    });
    craftingGrid.append(cell);
  });
}

// Actualiza el contador y el mensaje de finalización de recetas.
function actualizarProgresoRecetas() {
  recipeProgress.textContent =
    `${recipeState.discoveredIds.length}/${recipeChallenge.total} recetas descubiertas`;
  if (recipeState.solved) {
    statusMessage.textContent = `¡Reto completado! Puntaje: ${recipeState.finalScore}%. Los bonus siguen disponibles.`;
  }
}

// Muestra siluetas solo cuando el modo y la dificultad las permiten.
function mostrarSiluetas() {
  silhouetteBoard.replaceChildren();
  if (!recipeState.silhouetteActive || selectedDifficulty !== "normal") {
    silhouetteBoard.hidden = true;
    return;
  }
  silhouetteBoard.hidden = false;
  recipeChallenge.silhouettes.forEach((src) => {
    const figure = document.createElement("div");
    figure.className = "silhouette";
    figure.append(crearImagen(src, "Silueta de una respuesta"));
    silhouetteBoard.append(figure);
  });
}

// Lista los hallazgos bonus de la sesión actual.
function mostrarRecetasExtra() {
  eggCollection.replaceChildren();
  foundEggIds.forEach((egg) => {
    const item = document.createElement("li");
    item.textContent = egg.name;
    eggCollection.append(item);
  });
}

// Carga el reto, valida progreso guardado y prepara la mesa.
async function cargarRetoRecetas() {
  const payload = await solicitarJson(`recipes/${selectedDifficulty}/`);
  recipeChallenge = payload;
  activeDatasetVersion = payload.dataset_version;
  const key = crearClaveEstado(
    payload.day,
    "recipe",
    selectedDifficulty,
    payload.dataset_version,
  );
  const initialState = {
    discoveredIds: [],
    grid: Array(9).fill(null),
    silhouetteUsed: false,
    silhouetteActive: false,
    solved: false,
    finalScore: null,
  };
  const allowedIngredientIds = new Set(
    payload.ingredients.map((ingredient) => ingredient.id),
  );
  recipeState = leerEstadoGuardado(key, initialState, (saved) => (
    Array.isArray(saved.discoveredIds)
    && saved.discoveredIds.length <= payload.total
    && saved.discoveredIds.every((id) => typeof id === "string")
    && new Set(saved.discoveredIds).size === saved.discoveredIds.length
    && Array.isArray(saved.grid)
    && saved.grid.length === 9
    && saved.grid.every((id) => id === null || allowedIngredientIds.has(id))
    && typeof saved.silhouetteUsed === "boolean"
    && typeof saved.silhouetteActive === "boolean"
    && (!saved.silhouetteActive || saved.silhouetteUsed)
    && typeof saved.solved === "boolean"
    && (
      saved.solved
        ? [93, 96, 100].includes(saved.finalScore)
        : saved.finalScore === null
    )
    && (!saved.solved || saved.discoveredIds.length === payload.total)
  ));
  recipeState.storageKey = key;
  recipeState.discoveredIds = [...new Set(recipeState.discoveredIds)];
  recipeState.grid = Array.isArray(recipeState.grid) && recipeState.grid.length === 9
    ? recipeState.grid
    : Array(9).fill(null);
  foundEggIds = [];
  selectedIngredient = null;
  document.querySelector("#challenge-date").textContent =
    `RETO ${payload.day} · MINECRAFT ${payload.dataset_version}`;
  document.querySelector("#challenge-title").textContent = "Descubre las recetas";
  attemptCounter.textContent = `${payload.total} resultados`;
  wordGame.hidden = true;
  recipeGame.hidden = false;
  silhouetteToggle.hidden = selectedDifficulty !== "normal";
  silhouetteToggle.textContent = recipeState.silhouetteActive
    ? "Ocultar siluetas"
    : "Mostrar siluetas";
  mostrarPaletaIngredientes();
  mostrarMesaCrafteo();
  mostrarSiluetas();
  actualizarProgresoRecetas();
  mostrarRecetasExtra();
  if (!recipeState.solved) {
    statusMessage.textContent = "Combina ingredientes en la mesa y pulsa «Craftear». Los errores no penalizan.";
  }
  mostrarAvisoRecuperacion();
}

// Envía la cuadrícula y registra localmente la receta descubierta.
async function enviarReceta() {
  if (!recipeChallenge) return;
  document.querySelector("#craft-button").disabled = true;
  try {
    const result = await solicitarJson(`recipes/${selectedDifficulty}/submit/`, {
      method: "POST",
      body: JSON.stringify({
        grid: recipeState.grid,
        discovered_ids: recipeState.discoveredIds,
        found_egg_ids: foundEggIds.map((egg) => egg.id),
      }),
    });
    recipeResult.replaceChildren();
    if (!result.matched) {
      statusMessage.textContent = "Esa combinación no corresponde a una receta disponible.";
      return;
    }
    if (result.image_url) {
      recipeResult.append(crearImagen(result.image_url, result.name, "recipe-output-icon"));
    }
    const resultName = document.createElement("strong");
    resultName.textContent = result.name;
    recipeResult.append(resultName);
    if (result.repeat) {
      statusMessage.textContent = "Ya habías descubierto esa receta.";
      return;
    }
    if (result.is_daily) {
      recipeState.discoveredIds.push(result.id);
      if (result.completed) {
        recipeState.solved = true;
        const multiplier = !recipeState.silhouetteUsed
          ? 1
          : recipeState.silhouetteActive ? 0.93 : 0.96;
        recipeState.finalScore = Math.round(100 * multiplier);
      }
      guardarEstado(recipeState.storageKey, recipeState);
      actualizarProgresoRecetas();
      statusMessage.textContent = result.completed
        ? `¡Reto completado! Puntaje: ${recipeState.finalScore}%.`
        : `¡Receta descubierta! ${result.discovered_count}/${result.total}.`;
      reproducirSonido(true);
    } else {
      foundEggIds.push({ id: result.id, name: result.name });
      mostrarRecetasExtra();
      statusMessage.textContent = "¡Encontraste una receta bonus! No cuenta para el reto diario.";
      reproducirSonido(true);
    }
  } catch (error) {
    mostrarError(error);
  } finally {
    document.querySelector("#craft-button").disabled = false;
  }
}

// Abre el modo elegido y carga sus datos diarios.
async function entrarAlJuego() {
  mostrarPantalla(gameScreen);
  statusMessage.classList.remove("error");
  statusMessage.textContent = "Cargando reto diario…";
  window.clearTimeout(debounceTimer);
  guessInput.value = "";
  suggestions.replaceChildren();
  wordGame.hidden = true;
  recipeGame.hidden = true;
  recipeResult.replaceChildren();
  try {
    if (selectedMode === "recipe") {
      await cargarRetoRecetas();
    } else {
      await cargarRetoAdivinanza();
    }
  } catch (error) {
    mostrarError(error);
  }
}

// Busca el avatar en segundo plano sin impedir que se pueda jugar.
function resolverPerfil(nickname) {
  solicitarJson("profile/", {
    method: "POST",
    body: JSON.stringify({ nickname }),
  }).then((profile) => {
    if (activeNickname.toLocaleLowerCase() !== nickname.toLocaleLowerCase()) return;
    actualizarAvatarPerfil(profile, "Perfil público · propiedad no verificada");
  }).catch((error) => {
    if (activeNickname.toLocaleLowerCase() !== nickname.toLocaleLowerCase()) return;
    profileNote.textContent = `Avatar genérico · ${error.message}`;
    profileStatus.textContent = `No se pudo resolver el perfil: ${error.message}`;
  });
}

// Valida y recuerda el nickname antes de abrir la selección de modos.
function iniciarPerfil(event) {
  event.preventDefault();
  const nickname = nicknameInput.value.trim();
  if (!/^[A-Za-z0-9_]{3,16}$/.test(nickname)) {
    profileStatus.textContent =
      "Usa entre 3 y 16 letras, números o guiones bajos.";
    nicknameInput.focus();
    return;
  }
  activeNickname = nickname;
  localStorage.setItem("minecraftdle-nickname", nickname);
  profileStatus.textContent = "Nickname guardado en este navegador.";
  actualizarAvatarPerfil({ nickname, avatar_url: null });
  document.querySelector("#welcome-name").textContent = nickname;
  mostrarPantalla(selectScreen);
  resolverPerfil(nickname);
}

// Reproduce un tono breve si el jugador habilitó el sonido.
function reproducirSonido(solved) {
  if (!soundEnabled) return;
  const AudioContextClass = window.AudioContext || window.webkitAudioContext;
  if (!AudioContextClass) return;
  const context = new AudioContextClass();
  const oscillator = context.createOscillator();
  const gain = context.createGain();
  oscillator.frequency.value = solved ? 660 : 220;
  gain.gain.value = 0.06;
  oscillator.connect(gain);
  gain.connect(context.destination);
  oscillator.start();
  oscillator.stop(context.currentTime + 0.12);
  oscillator.addEventListener("ended", () => context.close());
}

mostrarIconosModo();
profileForm.addEventListener("submit", iniciarPerfil);
document.querySelector("#back-profile").addEventListener("click", () => {
  activeNickname = "";
  playerCard.hidden = true;
  mostrarPantalla(profileScreen);
});
document.querySelector("#back-selector").addEventListener("click", () => {
  window.clearTimeout(debounceTimer);
  mostrarPantalla(selectScreen);
});
modeCards.forEach((card) => {
  card.addEventListener("click", () => seleccionarModo(card.dataset.mode));
});
difficultyInputs.forEach((input) => {
  input.addEventListener("change", () => seleccionarDificultad(input.value));
});
document.querySelector("#play-button").addEventListener("click", entrarAlJuego);
guessInput.addEventListener("input", () => {
  window.clearTimeout(debounceTimer);
  debounceTimer = window.setTimeout(buscarCandidatos, 250);
});
document.querySelector("#clear-grid").addEventListener("click", () => {
  recipeState.grid = Array(9).fill(null);
  guardarEstado(recipeState.storageKey, recipeState);
  mostrarMesaCrafteo();
});
document.querySelector("#craft-button").addEventListener("click", enviarReceta);
silhouetteToggle.addEventListener("click", () => {
  recipeState.silhouetteActive = !recipeState.silhouetteActive;
  if (recipeState.silhouetteActive) recipeState.silhouetteUsed = true;
  silhouetteToggle.textContent = recipeState.silhouetteActive
    ? "Ocultar siluetas"
    : "Mostrar siluetas";
  guardarEstado(recipeState.storageKey, recipeState);
  mostrarSiluetas();
});
document.querySelector("#colorblind-toggle").addEventListener("change", (event) => {
  colorblindEnabled = event.target.checked;
  document.body.dataset.colorblind = String(colorblindEnabled);
  localStorage.setItem("minecraftdle-colorblind", String(colorblindEnabled));
});
document.querySelector("#sound-toggle").addEventListener("change", (event) => {
  soundEnabled = event.target.checked;
  localStorage.setItem("minecraftdle-sound", String(soundEnabled));
});
