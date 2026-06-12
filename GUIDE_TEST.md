# 🐱 AirBoard AI — Guide de test complet

## 1. Installation (à faire une seule fois)

```bat
install_windows.bat
```

> Prérequis : Python 3.11, Tesseract OCR installé dans
> `C:\Program Files\Tesseract-OCR\tesseract.exe`

---

## 2. Lancer l'application

```bat
run_windows.bat
```

ou manuellement :

```bat
.venv\Scripts\activate
python main.py
```

La fenêtre s'ouvre. La **caméra occupe tout l'écran**, le dessin se superpose dessus.
La barre d'outils est en haut (fond sombre).

---

## 3. Ce que vous verrez

| Zone | Contenu |
|------|---------|
| Toute la fenêtre | Flux caméra en direct |
| Superposé | Votre dessin (encre translucide) |
| Barre haute | Boutons cliquables avec raccourci |
| Bas de la caméra | HUD : mode actif, couleur, geste détecté, message |
| Panneau droit (seulement après `i`) | Sticker chat animé + info objet |

---

## 4. Test des couleurs par gestes

Levez la main bien visible devant la caméra.  
**Tenez le geste ~1 seconde** → un flash de confirmation apparaît.

| Geste | Couleur |
|-------|---------|
| 👌 Pouce + index collés (OK), 3 autres doigts levés | 🔴 Rouge |
| ✌️ Index + majeur levés | 🔵 Bleu |
| 3 doigts levés (index+majeur+annulaire) | 🟢 Vert |
| ✊ Poing fermé | ⚫ Noir |
| 🤙 Pouce + auriculaire levés | 🟡 Jaune |
| ✋ Main ouverte (4+ doigts) | 🧹 Grosse gomme |

> **Conseil** : Tenez le geste stable, à 40–80 cm de la caméra, main face à la caméra.
> Le flash coloré confirme que le geste a été reconnu — ne bougez plus pendant 1 seconde.

---

## 5. Test du dessin

1. Appuyez sur **D** (ou cliquez "✏ Dessin" dans la barre)
2. **Levez uniquement l'index** — les autres doigts baissés
3. Tracez dans l'air devant la caméra
4. Le trait apparaît superposé sur la caméra en temps réel
5. Changez la taille : **+** / **-**

---

## 6. Test de la gomme

- Appuyez **E** → petite gomme avec l'index seul
- **Main ouverte** (mode dessin) → grosse gomme automatique
- **C** → effacer tout le dessin d'un coup

---

## 7. Test de l'import d'image + sticker chat

1. Appuyez **I**
2. Une fenêtre de fichier s'ouvre → choisissez une image JPG ou PNG
3. L'objet est découpé automatiquement et placé sur la caméra
4. **Le panneau latéral droit** apparaît avec le chat animé (qui se balance !)
5. La patte de chat suit votre index
6. Déplacez l'objet : **index sur l'objet** → glissez-le
7. Zoomez : **pouce + index** pendant le déplacement
8. **X** pour supprimer l'objet → le panneau chat disparaît

---

## 8. Test de l'OCR

1. Dessinez une lettre ou un mot en grand sur l'écran (en blanc sur fond sombre)
2. Appuyez **O**
3. Le résultat s'affiche dans la barre de message en bas
4. Le fichier texte est sauvegardé dans `outputs/`

> Pour de bons résultats : lettres grandes, séparées, tracé épais (+/+ quelques fois).

---

## 9. Test du volume

1. Appuyez **V** → mode volume
2. La barre de volume apparaît sur le côté droit de la caméra
3. **Écartez pouce et index** pour viser un niveau (0–100%)
4. **Baissez l'auriculaire** pour appliquer le volume
5. Si `pycaw` est disponible, le volume système change.
   Sinon, la barre est visuelle (marquée `VOL*`)

---

## 10. Test de la souris virtuelle

1. Appuyez **M**
2. Levez l'index → le curseur Windows suit votre doigt
3. **Rapprochez pouce et index** (pincement) → clic gauche
4. Pour revenir au dessin : appuyez **D**

---

## 11. Raccourcis clavier complets

| Touche | Action |
|--------|--------|
| D | Mode dessin |
| E | Mode gomme |
| M | Mode souris |
| V | Mode volume |
| I | Importer une image |
| X | Supprimer l'objet importé |
| O | Lancer l'OCR |
| C | Effacer le dessin |
| S | Sauvegarder |
| 1 / R | Couleur rouge |
| 2 / B | Couleur bleu |
| 3 / G | Couleur vert |
| 4 / N | Couleur noir |
| 5 / J | Couleur jaune |
| + / = | Trait plus épais |
| - | Trait plus fin |
| [ | Réduire l'objet importé |
| ] | Agrandir l'objet importé |
| < ou ← | Bouton précédent |
| > ou → | Bouton suivant |
| Entrée / Espace | Appliquer la sélection |
| Q | Quitter |

---

## 12. Dépannage rapide

| Problème | Solution |
|----------|----------|
| Caméra ne s'ouvre pas | `python main.py --camera 1` |
| Couleurs instables | Tenez le geste ~1 s, éclairage correct |
| OCR mauvais résultat | Écriture plus grande, trait épais |
| Volume ne marche pas | Normal sous Mac/Linux → barre visuelle uniquement |
| Objet pas découpé | Préférez image sur fond uni (blanc ou bleu clair) |
| Main non détectée | Éclairage suffisant, main face caméra |
