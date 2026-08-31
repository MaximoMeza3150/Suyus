# Banco de ejercicios de matemática · Institución Educativa #54182 (UGEL Chincheros)

Aplicación web hecha en **Django** para practicar los 6 000 ejercicios del banco 2026
(Aritmética, Álgebra y Geometría de 5to y 6to de primaria).

- El alumno entra con su usuario y ve un panel con las **tres materias**.
- Cada materia empieza en la dificultad **1 · Muy fácil**.
- Cada ejercicio se muestra con **5 alternativas**: la correcta, tres distractores
  parecidos y una alternativa evidentemente falsa.
- Al responder **10 ejercicios seguidos sin equivocarse**, la materia **sube de nivel**
  (1 → 5). Un error devuelve el contador a cero, pero nunca baja el nivel alcanzado.
- El profesor entra con su propio usuario, registra alumnos, ve el nivel y el porcentaje
  de aciertos de cada uno, revisa su historial y consulta todo el banco de ejercicios.

---

## 1. Requisitos

- Python 3.10 o superior
- Visual Studio Code (opcional, con la extensión oficial *Python*)

## 2. Puesta en marcha

Abre la carpeta `banco_web` en VS Code y ejecuta en la terminal integrada:

```bash
# 1) Entorno virtual
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

# 2) Instalar Django
pip install -r requirements.txt

# 3) Levantar el servidor
python manage.py runserver
```

Abre <http://127.0.0.1:8000/> en el navegador.

> El proyecto ya incluye `db.sqlite3` con los **6 000 ejercicios cargados** y los
> usuarios de prueba, así que no hace falta ningún paso adicional.

### Cuentas de prueba

| Rol | Usuario | Contraseña |
|---|---|---|
| Profesora | `profesora` | `chincheros2026` |
| Alumno de 5to | `alumno5` | `chincheros2026` |
| Alumno de 6to | `alumno6` | `chincheros2026` |
| Administrador (`/admin/`) | `admin` | `admin2026` |

**Cambia estas contraseñas antes de usar la aplicación con alumnos reales.**

## 3. Reconstruir la base desde cero

Si borras `db.sqlite3` o quieres empezar limpio:

```bash
python manage.py migrate          # crea las tablas
python manage.py cargar_banco     # carga datos/banco.json (6 000 ejercicios + alternativas)
python manage.py crear_demo       # crea profesora, alumnos de prueba y el usuario admin
```

Para crear tu propio administrador: `python manage.py createsuperuser`.

## 4. Pruebas automáticas

```bash
python manage.py test core
```

Verifican que el alumno empiece en «muy fácil», que suba de nivel a los 10 aciertos
seguidos, que un error reinicie la racha y que solo se sirvan ejercicios de su grado y nivel.

## 5. Estructura del proyecto

```
banco_web/
├── manage.py
├── requirements.txt
├── db.sqlite3                  ← base ya cargada (6 000 ejercicios + usuarios demo)
├── datos/
│   └── banco.json              ← banco original (fuente para cargar_banco)
├── config/                     ← configuración del proyecto
│   ├── settings.py             ← ACIERTOS_PARA_SUBIR = 10 (aquí se cambia la regla)
│   └── urls.py
└── core/                       ← aplicación principal
    ├── models.py               ← Ejercicio, Perfil, Progreso, Intento
    ├── views.py                ← panel del alumno, práctica, panel del profesor
    ├── forms.py                ← alta de alumnos
    ├── alternativas.py         ← genera las 5 opciones de cada ejercicio
    ├── tests.py
    ├── management/commands/
    │   ├── cargar_banco.py
    │   └── crear_demo.py
    ├── templates/core/         ← plantillas HTML
    └── static/core/estilos.css ← hoja de estilos (sin dependencias externas)
```

## 6. Ajustes frecuentes

| Qué quieres cambiar | Dónde |
|---|---|
| Cuántos aciertos seguidos hacen subir de nivel | `config/settings.py` → `ACIERTOS_PARA_SUBIR` |
| Grados disponibles al registrar un alumno | `core/forms.py` → `AlumnoForm.grado` |
| Textos de las alternativas evidentemente falsas | `core/alternativas.py` → `ABSURDOS` |
| Nombre del colegio, UGEL y año | `config/settings.py` → `COLEGIO`, `UGEL`, `ANIO_LECTIVO` |
| Colores e íconos de cada materia | `core/models.py` → `COLORES`, `ICONOS` |
| Diseño general | `core/static/core/estilos.css` |

## 7. Notas

- El banco cubre **5to y 6to de primaria**, que son los grados del sílabus 2026 entregado.
  Si más adelante se agrega un sílabus de 4to, basta con generar sus ejercicios en
  `datos/banco.json` con el mismo formato y volver a ejecutar `cargar_banco`.
- Para poner la aplicación en la red del colegio: en `config/settings.py` pon
  `DEBUG = False`, cambia `SECRET_KEY`, define `ALLOWED_HOSTS` con la IP del servidor
  y ejecuta `python manage.py collectstatic`.
