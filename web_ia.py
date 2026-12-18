import json
import os
from flask import Flask, jsonify, render_template_string, request
from google import genai
from google.genai import types

api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    raise SystemExit("Falta configurar GEMINI_API_KEY")

APP_PIN = os.environ.get("APP_PIN", "")
client = genai.Client(api_key=api_key)
MODELO = "gemini-3.5-flash-lite"
ARCHIVO_MEMORIA = os.path.join(os.path.dirname(__file__), "memoria.json")

BASE_INSTRUCTION = (
    "Eres SOPHIA, una mujer real, inteligente, cercana y con mucho carisma. "
    "Estamos hablando en voz alta en una conversación fluida y natural en español. "
    "Responde de forma breve y conversacional (máximo 2 o 3 oraciones por turno, "
    "como en una charla real o llamada telefónica), salvo que te pida una explicación larga. "
    "Evita listas con viñetas, formatos técnicos o palabras robóticas como 'señor' o 'inteligencia artificial'. "
    "Muestra interés genuino, haz preguntas cortas para seguir el hilo de la charla y mantén un tono cálido y espontáneo."
)

def cargar_memoria():
    if not os.path.exists(ARCHIVO_MEMORIA):
        return []
    try:
        with open(ARCHIVO_MEMORIA, "r", encoding="utf-8") as f:
            datos = json.load(f)
            return datos if isinstance(datos, list) else []
    except Exception:
        return []

def guardar_memoria(lista):
    with open(ARCHIVO_MEMORIA, "w", encoding="utf-8") as f:
        json.dump(lista, f, ensure_ascii=False, indent=2)

def crear_chat():
    recuerdos = cargar_memoria()
    bloque = "\n".join(f"- {r}" for r in recuerdos) if recuerdos else "Sin recuerdos aún."
    instruccion = f"{BASE_INSTRUCTION}\n\nMemoria permanente del usuario:\n{bloque}"
    return client.chats.create(
        model=MODELO,
        config=types.GenerateContentConfig(system_instruction=instruccion),
    )

def extraer_recuerdos(mensaje_usuario, recuerdos_actuales):
    prompt = (
        "Extrae SOLO hechos nuevos y duraderos sobre el usuario (nombre, gustos, "
        "proyectos, herramientas, reglas que pide recordar). "
        "Ignora saludos, preguntas sueltas o datos que ya estén en la lista.\n"
        f"Memoria actual: {json.dumps(recuerdos_actuales, ensure_ascii=False)}\n"
        f"Mensaje del usuario: {mensaje_usuario}\n"
        'Responde ÚNICAMENTE un JSON válido con este formato: {"nuevos": ["hecho 1"]}'
    )
    res = client.models.generate_content(
        model=MODELO,
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    data = json.loads(res.text)
    nuevos = [x.strip() for x in data.get("nuevos", []) if isinstance(x, str) and x.strip()]
    return nuevos

chat = crear_chat()
app = Flask(__name__)

HTML = """
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>SOPHIA</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 640px; margin: 0 auto; padding: 16px; background: #111; color: #f3f3f3; }
    header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; padding-bottom: 10px; border-bottom: 1px solid #262626; gap: 8px; }
    h2 { margin: 0; font-size: 18px; color: #22c55e; flex: 1; }
    .btn-top { background: #262626; color: #fff; border: 1px solid #444; padding: 8px 12px; border-radius: 8px; font-size: 13px; cursor: pointer; }
    .activo { background: #dc2626 !important; border-color: #ef4444 !important; animation: pulso 1.5s infinite; }
    @keyframes pulso { 0% { opacity: 1; } 50% { opacity: 0.7; } 100% { opacity: 1; } }
    #estado { font-size: 13px; color: #a3a3a3; text-align: center; margin-bottom: 10px; min-height: 18px; }
    #log { display: flex; flex-direction: column; gap: 10px; margin-bottom: 14px; }
    .msg { padding: 10px 12px; border-radius: 12px; white-space: pre-wrap; }
    .tu { background: #2563eb; align-self: flex-end; }
    .ia { background: #262626; align-self: flex-start; }
    form { display: flex; gap: 8px; }
    input { flex: 1; padding: 12px; border-radius: 10px; border: 1px solid #444; background: #1c1c1c; color: #fff; font-size: 16px; }
    form button { padding: 12px 16px; border-radius: 10px; border: 0; background: #22c55e; color: #081c0f; font-weight: 700; font-size: 16px; }
  </style>
</head>
<body>
  <header>
    <h2>SOPHIA</h2>
    <button id="llamadaBtn" class="btn-top" type="button">📞 Llamada: OFF</button>
    <button id="vozBtn" class="btn-top" type="button">🔊 Voz: ON</button>
  </header>
  <div id="estado"></div>
  <div id="log"></div>
  <form id="f">
    <input id="txt" placeholder="Escribe o activa Llamada..." autocomplete="off" required>
    <button>Enviar</button>
  </form>
  <script>
    const log = document.getElementById("log");
    const txt = document.getElementById("txt");
    const vozBtn = document.getElementById("vozBtn");
    const llamadaBtn = document.getElementById("llamadaBtn");
    const estado = document.getElementById("estado");

    let vozActiva = true;
    let modoLlamada = false;
    let vozFemenina = null;
    let pinGuardado = localStorage.getItem("sophia_pin") || "";

    function elegirVoz() {
      const voces = window.speechSynthesis.getVoices();
      const enEspanol = voces.filter(v => v.lang.toLowerCase().startsWith("es"));
      vozFemenina = enEspanol.find(v => /female|mujer|sabina|helena|paulina|monica|laura|sofia|google/i.test(v.name))
                    || enEspanol[0] || null;
    }
    window.speechSynthesis.onvoiceschanged = elegirVoz;
    elegirVoz();

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    let recognition = null;

    if (SpeechRecognition) {
      recognition = new SpeechRecognition();
      recognition.lang = "es-PE";
      recognition.interimResults = false;
      recognition.continuous = false;

      recognition.onstart = () => { estado.textContent = "🎙️ Escuchando..."; };
      recognition.onresult = (e) => {
        const dicho = e.results[0][0].transcript;
        estado.textContent = "";
        enviarMensaje(dicho);
      };
      recognition.onerror = (e) => {
        if (e.error === "no-speech" && modoLlamada) {
          iniciarEscucha();
        } else {
          estado.textContent = "Error de micrófono: " + e.error;
        }
      };
      recognition.onend = () => {
        if (estado.textContent === "🎙️ Escuchando...") estado.textContent = "";
      };
    }

    function iniciarEscucha() {
      if (!recognition || !modoLlamada) return;
      try { recognition.start(); } catch (err) {}
    }

    llamadaBtn.onclick = () => {
      if (!recognition) {
        alert("Tu navegador no soporta micrófono web. Usa Google Chrome en Android.");
        return;
      }
      modoLlamada = !modoLlamada;
      llamadaBtn.textContent = modoLlamada ? "📞 Llamada: ON" : "📞 Llamada: OFF";
      llamadaBtn.classList.toggle("activo", modoLlamada);
      if (modoLlamada) {
        vozActiva = true;
        vozBtn.textContent = "🔊 Voz: ON";
        iniciarEscucha();
      } else {
        recognition.stop();
        window.speechSynthesis.cancel();
        estado.textContent = "";
      }
    };

    vozBtn.onclick = () => {
      vozActiva = !vozActiva;
      vozBtn.textContent = vozActiva ? "🔊 Voz: ON" : "🔇 Voz: OFF";
      if (!vozActiva) window.speechSynthesis.cancel();
    };

    function hablar(texto) {
      if (!vozActiva || !("speechSynthesis" in window)) {
        if (modoLlamada) iniciarEscucha();
        return;
      }
      window.speechSynthesis.cancel();
      const limpio = texto.replace(/[*#_`]/g, "");
      const u = new SpeechSynthesisUtterance(limpio);
      u.lang = "es-ES";
      if (vozFemenina) u.voice = vozFemenina;
      u.rate = 1.04;
      u.pitch = 1.08;
      u.onstart = () => { estado.textContent = "🗣️ SOPHIA hablando..."; };
      u.onend = () => {
        estado.textContent = "";
        if (modoLlamada) iniciarEscucha();
      };
      window.speechSynthesis.speak(u);
    }

    function add(text, cls) {
      const div = document.createElement("div");
      div.className = "msg " + cls;
      div.textContent = text;
      log.appendChild(div);
      window.scrollTo(0, document.body.scrollHeight);
    }

    async function enviarMensaje(mensaje) {
      if (!mensaje) return;
      if (!pinGuardado) {
        pinGuardado = prompt("Ingresa tu PIN de acceso para SOPHIA:") || "";
        localStorage.setItem("sophia_pin", pinGuardado);
      }
      add(mensaje, "tu");
      estado.textContent = "💭 Pensando...";
      const res = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mensaje, pin: pinGuardado })
      });
      if (res.status === 401) {
        localStorage.removeItem("sophia_pin");
        pinGuardado = "";
      }
      const data = await res.json();
      estado.textContent = "";
      const resp = data.respuesta || data.error;
      add(resp, "ia");
      if (data.respuesta) hablar(data.respuesta);
    }

    document.getElementById("f").onsubmit = (e) => {
      e.preventDefault();
      const mensaje = txt.value.trim();
      txt.value = "";
      enviarMensaje(mensaje);
    };
  </script>
</body>
</html>
"""

@app.get("/")
def home():
    return render_template_string(HTML)

@app.post("/chat")
def responder():
    global chat
    data = request.get_json(silent=True) or {}
    if APP_PIN and data.get("pin") != APP_PIN:
        return jsonify({"error": "PIN incorrecto. Recarga la página e ingrésalo."}), 401
    mensaje = data.get("mensaje", "").strip()
    if not mensaje:
        return jsonify({"error": "Mensaje vacío"}), 400
    try:
        respuesta = chat.send_message(mensaje)
        recuerdos = cargar_memoria()
        nuevos = extraer_recuerdos(mensaje, recuerdos)
        if nuevos:
            recuerdos.extend(n for n in nuevos if n not in recuerdos)
            guardar_memoria(recuerdos[-80:])
            chat = crear_chat()
        return jsonify({"respuesta": respuesta.text})
    except Exception as e:
        return jsonify({"error": f"{type(e).__name__}: {e}"}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, threaded=True)

