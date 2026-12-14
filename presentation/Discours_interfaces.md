# Discours 2 : application web (Boubakker)

Durée : **environ 4 minutes**, juste après la présentation PowerPoint d'Abdelwaheb (`Discours.md`).
Les passages en *[italique entre crochets]* sont des gestes à faire, pas du texte à lire.

**Avant l'appel Google Meet :**

- lancer `streamlit run app.py` et ouvrir http://localhost:8501 ;
- garder le modèle « Référence » par défaut ;
- utiliser la patiente **PAT-00022, MANSOURI Salma** (état « Modérée »), avec un horizon de **7 jours** ;
- partager l'onglet de l'application dans Meet.

---

## 1. Introduction

*[Page Tableau de bord]*

Merci Abdelwaheb. Je vais maintenant vous montrer notre application, qui utilise le modèle que nous venons de voir.

## 2. Tableau de bord

Voici le tableau de bord. Nous avons 30 patients et près de 1 500 observations, toutes synthétiques.

Nous voyons la répartition des patients selon leur état et, plus bas, la matrice de transition. L'application affiche aussi les patients à surveiller, c'est-à-dire ceux en état sévère ou critique.

## 3. Patients

*[Page Patients]*

Sur cette page, nous pouvons rechercher, ajouter, modifier ou supprimer un patient.

## 4. Observations

*[Page Observations, choisir PAT-00022]*

Ici, nous enregistrons l'état du patient chaque jour. Prenons cette patiente : la courbe montre son évolution. Son dernier état est « Modérée », et c'est lui qui sert de point de départ à la prédiction.

## 5. Prédiction

*[Page Prédiction, choisir PAT-00022, horizon 7, cliquer sur « Calculer la prédiction »]*

C'est la page la plus importante. Nous gardons la même patiente, nous choisissons sept jours, et nous lançons le calcul.

Nous retrouvons les résultats de l'exemple précédent : 42 % de chances d'être dans l'état Sain, et environ 27 % de risque de passer par l'état critique. Au total, elle a 61 % de chances d'aller mieux qu'aujourd'hui.

*[Onglet Évolution]*

Ce graphique montre la probabilité de chaque état, jour après jour.

*[Onglet Calcul détaillé]*

Ici, nous affichons les étapes du calcul, avec les vrais nombres.

*[Onglet Vérification Monte-Carlo]*

Et ici, nous simulons 5 000 trajectoires au hasard. Les résultats sont très proches du calcul exact, avec un écart maximal d'environ 1,5 point.

## 6. Modèles de Markov

*[Page Modèles de Markov, onglet Matrice & graphe]*

Cette page montre la matrice sous forme de graphe : chaque flèche est un passage possible entre deux états.

*[Onglet Estimer depuis les données]*

Nous pouvons aussi estimer la matrice à partir des observations, ou saisir notre propre matrice, par exemple pour simuler l'effet d'un traitement.

## 7. Historique et Théorie

*[Page Historique & audit, puis page Théorie]*

Enfin, l'historique garde les prédictions enregistrées et les modifications de la base. La page Théorie regroupe les explications mathématiques.

## 8. Conclusion

Pour conclure, notre application permet de suivre un patient, de prédire son évolution et de comprendre chaque calcul.

Plus tard, nous pourrions l'améliorer avec une matrice différente selon l'âge ou la maladie.

Merci pour votre attention. Nous sommes à votre disposition pour vos questions.
