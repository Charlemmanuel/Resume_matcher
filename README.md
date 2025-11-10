# 🤖 AI CV Matcher

![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![Docker](https://img.shields.io/badge/Docker-Ready-blue)
![Made with FastAPI](https://img.shields.io/badge/Made%20with-FastAPI-green)
![Frontend](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-blueviolet)

> **AI CV Matcher** est une application full-stack qui compare ton CV et une offre d’emploi pour calculer ton taux de compatibilité à l’aide d’algorithmes de matching sémantique.  
> Accessible depuis ton ordinateur 💻 ou ton téléphone 📱 via Docker.

---

## 🚀 Fonctionnalités principales

- 📄 **Upload de CV** (PDF ou DOCX)  
- 🔍 **Analyse automatique** du contenu (skills, expérience, éducation, langues, etc.)  
- 🧠 **Matching intelligent** avec scoring détaillé  
- 📊 **Visualisation claire** des points forts et axes d’amélioration  
- 🌐 **Interface responsive** (PC & mobile)  
- 🐳 **Déploiement complet avec Docker Compose**

---

## 🧰 Stack technique

| Composant | Technologie |
|------------|-------------|
| **Frontend** | React • Vite • TypeScript • TailwindCSS |
| **Backend** | FastAPI • Python 3.11 |
| **Proxy** | Nginx (reverse proxy `/api`) |
| **Base de données** | SQLite (temporaire ou montée via volume) |
| **Conteneurisation** | Docker & Docker Compose |

---

## ⚙️ Installation locale

### 1️⃣ Cloner le dépôt

```bash
git clone https://github.com/charlxxxx/ai-cv-matcher.git
cd ai-cv-matcher
