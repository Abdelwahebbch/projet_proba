## 1. Le problème et sa modélisation

On souhaite estimer **comment l'état de santé d'un patient va évoluer** dans les jours à venir,
à partir de son état actuel. L'évolution est incertaine : un patient en état modéré peut
s'améliorer, rester stable ou s'aggraver. On modélise donc l'état de santé comme un
**processus aléatoire à temps discret** $(X_n)_{n \ge 0}$, où $X_n$ est l'état du patient au jour $n$.

**Espace d'états** (fini, ordonné par gravité) :

| Indice | État | Description (simplifiée) |
|:-:|---|---|
| 0 | Sain | aucun symptôme |
| 1 | Légère | symptômes légers, simple surveillance |
| 2 | Modérée | traitement et suivi réguliers |
| 3 | Sévère | hospitalisation |
| 4 | Critique | soins intensifs |

$$E = \{0, 1, 2, 3, 4\}, \qquad k = |E| = 5$$

**Pas de temps** : 1 transition = 1 jour.

---

## 2. Rappels théoriques

### 2.1 Chaîne de Markov

$(X_n)$ est une **chaîne de Markov** si, pour tout $n$ et tous états $i_0, \dots, i_{n-1}, i, j$ :

$$P(X_{n+1} = j \mid X_n = i, X_{n-1} = i_{n-1}, \dots, X_0 = i_0) = P(X_{n+1} = j \mid X_n = i)$$

C'est la **propriété de Markov** (absence de mémoire) : *l'état de demain ne dépend du passé
qu'à travers l'état d'aujourd'hui.*

La chaîne est **homogène** si cette probabilité ne dépend pas de $n$ :

$$p_{ij} = P(X_{n+1} = j \mid X_n = i) \quad \text{pour tout } n$$

### 2.2 Matrice de transition

Les $p_{ij}$ forment la **matrice de transition** $P = (p_{ij})_{i,j \in E}$, de taille $k \times k$.
La ligne $i$ est la loi de l'état du lendemain sachant l'état $i$ aujourd'hui. $P$ est une
**matrice stochastique** :

$$p_{ij} \ge 0 \qquad \text{et} \qquad \sum_{j \in E} p_{ij} = 1 \quad \forall i$$

Ces deux conditions sont vérifiées par le code (`validate_stochastic_matrix`) **et** par la base
de données (contrainte `CHECK` sur chaque probabilité + contrôle SQL de la somme de chaque ligne).

### 2.3 Distribution de l'état et équations de Chapman–Kolmogorov

On note $\pi(n) = \big(P(X_n = 0), \dots, P(X_n = 4)\big)$ le **vecteur-ligne** des probabilités
au jour $n$. Par la formule des probabilités totales :

$$\pi_j(n+1) = \sum_{i \in E} P(X_n = i)\, P(X_{n+1} = j \mid X_n = i) = \sum_{i} \pi_i(n)\, p_{ij}$$

soit, matriciellement, $\pi(n+1) = \pi(n)\, P$. Par récurrence :

$$\boxed{\pi(n) = \pi(0)\, P^n}$$

Les **probabilités de transition en $n$ pas** $p^{(n)}_{ij} = P(X_{m+n} = j \mid X_m = i)$ sont les
coefficients de $P^n$ et vérifient les **équations de Chapman–Kolmogorov** :

$$p^{(m+n)}_{ij} = \sum_{l \in E} p^{(m)}_{il}\, p^{(n)}_{lj} \qquad\Longleftrightarrow\qquad P^{m+n} = P^m P^n$$

Si le patient est observé dans l'état $i$, $\pi(0) = \delta_i$ (1 en position $i$, 0 ailleurs) et
$\pi(n)$ est simplement **la ligne $i$ de $P^n$**.

### 2.4 Classification des états

* $j$ est **accessible** depuis $i$ ($i \to j$) s'il existe $n$ avec $p^{(n)}_{ij} > 0$ ;
  $i$ et $j$ **communiquent** si $i \to j$ et $j \to i$.
* La chaîne est **irréductible** si tous les états communiquent (une seule classe).
* La **période** de $i$ est $d(i) = \mathrm{pgcd}\{n \ge 1 : p^{(n)}_{ii} > 0\}$ ; la chaîne est
  **apériodique** si $d = 1$ (c'est le cas dès qu'un $p_{ii} > 0$).
* Une chaîne est **régulière** s'il existe $n$ tel que $P^n > 0$ (tous coefficients strictement
  positifs) ; pour une chaîne finie, cela équivaut à *irréductible + apériodique*.
* Un état est **absorbant** si $p_{ii} = 1$.

L'application calcule ces propriétés (accessibilité par fermeture transitive de Warshall, période
par pgcd des longueurs de cycles, régularité en testant $P^n > 0$ jusqu'à la borne de Wielandt
$(k-1)^2 + 1$).

### 2.5 Loi stationnaire et convergence

Une loi $\pi^*$ est **stationnaire** si $\pi^* P = \pi^*$ et $\sum_j \pi^*_j = 1$.

**Théorème (ergodique, chaînes finies).** Si $P$ est régulière, $\pi^*$ existe, est unique, et pour
toute loi initiale :

$$\lim_{n \to \infty} \pi(0) P^n = \pi^* \qquad\text{(toutes les lignes de } P^n \text{ tendent vers } \pi^*)$$

$\pi^*_j$ s'interprète comme la **proportion du temps passée à long terme dans l'état $j$**.
Calcul : on résout le système linéaire $(P^\top - I)\,\pi^{*\top} = 0$ complété par
$\mathbf{1}^\top \pi^* = 1$.

La vitesse de convergence est mesurée par la **distance en variation totale**
$d_{TV}(\pi(n), \pi^*) = \tfrac12 \sum_j |\pi_j(n) - \pi^*_j|$.

**Théorème de Kac.** Le temps moyen de retour en $i$ vaut $m_{ii} = 1 / \pi^*_i$.

### 2.6 Temps moyens d'atteinte (analyse au premier pas)

Soit $T_c = \inf\{n \ge 0 : X_n = c\}$ le premier instant où l'on atteint l'état cible $c$, et
$m_i = E[T_c \mid X_0 = i]$. En conditionnant sur le premier pas :

$$m_c = 0, \qquad m_i = 1 + \sum_{j \ne c} p_{ij}\, m_j \quad (i \ne c)$$

c'est-à-dire $(I - Q)\, m = \mathbf{1}$ où $Q$ est $P$ privée de la ligne et de la colonne $c$.
Avec $c = $ Sain, $m_i$ est le **temps moyen de guérison** depuis l'état $i$.

### 2.7 Probabilité d'atteindre un état avant l'instant $n$

Pour calculer $P(T_c \le n)$ (« risque de passer par l'état Critique d'ici $n$ jours »), on rend
l'état $c$ **absorbant** : $\tilde P$ est égale à $P$ sauf la ligne $c$, remplacée par $\delta_c$.
Une trajectoire de la chaîne modifiée est « bloquée » en $c$ dès la première visite, donc :

$$P(T_c \le n \mid X_0 = i) = \big[\delta_i\, \tilde P^{\,n}\big]_c$$

---

## 3. Construction de la matrice de transition

### 3.1 Matrice de référence (à dire d'experts, synthétique)

| depuis \ vers | Sain | Légère | Modérée | Sévère | Critique | Σ |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| **Sain**     | 0.85 | 0.10 | 0.04 | 0.01 | 0.00 | 1 |
| **Légère**   | 0.30 | 0.50 | 0.15 | 0.04 | 0.01 | 1 |
| **Modérée**  | 0.10 | 0.25 | 0.45 | 0.15 | 0.05 | 1 |
| **Sévère**   | 0.02 | 0.08 | 0.25 | 0.45 | 0.20 | 1 |
| **Critique** | 0.00 | 0.02 | 0.08 | 0.30 | 0.60 | 1 |

Principes de construction :

1. **Forte diagonale** (inertie) : d'un jour à l'autre, l'état change rarement ($p_{ii}$ entre 0,45 et 0,85).
2. **Transitions locales** : passer à un état voisin est plus probable que « sauter » plusieurs niveaux.
3. **Asymétrie** : depuis les états légers, l'amélioration est plus probable que l'aggravation ;
   les états graves sont plus persistants.
4. **Stochasticité** : chaque ligne somme exactement à 1.

Ces valeurs sont **fictives** et servent uniquement à la démonstration.

### 3.2 Estimation à partir des données : maximum de vraisemblance

Les observations quotidiennes enregistrées forment des réalisations de la chaîne. On compte
$n_{ij}$ = nombre de transitions $i \to j$ observées (deux observations **consécutives** d'un même
patient, séparées d'**exactement 1 jour** — sinon ce n'est pas une transition « en un pas »
et la paire est ignorée). En SQL, ces paires sont extraites avec la fonction fenêtre `LAG`.

La vraisemblance de séquences observées $x_0, \dots, x_T$ (conditionnellement à $x_0$) est :

$$L(P) = \prod_{t} p_{x_t x_{t+1}} = \prod_{i,j} p_{ij}^{\,n_{ij}}, \qquad
\log L = \sum_{i,j} n_{ij} \log p_{ij}$$

On maximise sous les contraintes $\sum_j p_{ij} = 1$ (Lagrangien
$\mathcal{L} = \sum n_{ij}\log p_{ij} - \sum_i \lambda_i(\sum_j p_{ij} - 1)$) :

$$\frac{\partial \mathcal L}{\partial p_{ij}} = \frac{n_{ij}}{p_{ij}} - \lambda_i = 0
\;\Rightarrow\; p_{ij} = \frac{n_{ij}}{\lambda_i}
\;\Rightarrow\; \boxed{\hat p_{ij} = \frac{n_{ij}}{n_i}}, \quad n_i = \sum_j n_{ij}$$

C'est la **fréquence empirique** des transitions. Compléments implémentés :

* **Lissage de Laplace** (a priori de Dirichlet$(\alpha)$) : $\hat p_{ij} = \dfrac{n_{ij} + \alpha}{n_i + k\alpha}$,
  évite les probabilités nulles par manque de données.
* **Erreur type** asymptotique : $\mathrm{se}(\hat p_{ij}) = \sqrt{\hat p_{ij}(1 - \hat p_{ij}) / n_i}$.
* **Ligne sans donnée** ($n_i = 0$) : la ligne de la matrice de référence est utilisée et signalée.

**Résultat sur les données de démonstration** (30 patients simulés, graine 42) : 1 371 transitions,
$n_i = (657, 249, 207, 164, 94)$. Ligne « Sain » estimée : $(0.846, 0.107, 0.035, 0.012, 0)$ contre
$(0.85, 0.10, 0.04, 0.01, 0)$ pour la matrice génératrice ; l'écart maximal sur toute la matrice est
de 0,044 (lignes « Sévère » et « Critique », les moins observées). L'estimateur **retrouve la matrice
qui a généré les données** (consistance de l'EMV, vérifiée aussi par un test sur 200 000 pas avec une
erreur < 0,02).

### 3.3 Matrices personnalisées

L'utilisateur peut saisir sa propre matrice (par exemple pour simuler l'effet d'un traitement qui
augmente les probabilités d'amélioration). Elle est refusée si elle n'est pas stochastique.

---

## 4. Algorithme de prédiction

Entrées : patient, modèle $P$, horizon $n$.

1. $i \leftarrow$ état de la **dernière observation** du patient (ou état choisi : scénario « et si ? »).
2. $\pi(0) \leftarrow \delta_i$.
3. Pour $t = 1, \dots, n$ : $\pi(t) \leftarrow \pi(t-1)\, P$ (coût $O(n k^2)$).
4. Indicateurs déduits de $\pi(n)$ :
   * **état le plus probable** $\arg\max_j \pi_j(n)$ ;
   * **gravité attendue** $E[X_n] = \sum_j j\, \pi_j(n)$ (échelle 0–4) ;
   * **risque critique** $P(T_{\text{Critique}} \le n)$ (§ 2.7) ;
   * **temps moyen de guérison** $m_i$ (§ 2.6) ;
   * **loi stationnaire** $\pi^*$ et **horizon de convergence** (premier $n$ tel que $d_{TV} < 10^{-3}$).
5. Enregistrement (optionnel) de l'en-tête et des $(n+1) \times k$ probabilités en **une seule transaction**.

---

## 5. Exemple chiffré complet

**Patient en état Modéré** ($i = 2$), modèle de référence.

**Pas 0.** $\pi(0) = (0,\ 0,\ 1,\ 0,\ 0)$.

**Pas 1.** $\pi(1) = \pi(0) P$ = ligne 2 de $P$ :

$$\pi(1) = (0.10,\ 0.25,\ 0.45,\ 0.15,\ 0.05)$$

**Pas 2.** $\pi_j(2) = \sum_l \pi_l(1)\, p_{lj}$ :

$$\pi_{\text{Sain}}(2) = 0.10\times0.85 + 0.25\times0.30 + 0.45\times0.10 + 0.15\times0.02 + 0.05\times0 = 0.2080$$
$$\pi_{\text{Légère}}(2) = 0.10\times0.10 + 0.25\times0.50 + 0.45\times0.25 + 0.15\times0.08 + 0.05\times0.02 = 0.2605$$
$$\pi_{\text{Modérée}}(2) = 0.10\times0.04 + 0.25\times0.15 + 0.45\times0.45 + 0.15\times0.25 + 0.05\times0.08 = 0.2855$$
$$\pi_{\text{Sévère}}(2) = 0.10\times0.01 + 0.25\times0.04 + 0.45\times0.15 + 0.15\times0.45 + 0.05\times0.30 = 0.1610$$
$$\pi_{\text{Critique}}(2) = 0.10\times0 + 0.25\times0.01 + 0.45\times0.05 + 0.15\times0.20 + 0.05\times0.60 = 0.0850$$

Vérification : $0.2080 + 0.2605 + 0.2855 + 0.1610 + 0.0850 = 1$. On retrouve bien la ligne 2 de $P^2$
(Chapman–Kolmogorov).

**Évolution sur plusieurs horizons :**

| $n$ (jours) | Sain | Légère | Modérée | Sévère | Critique | $E[X_n]$ | Plus probable |
|:-:|:-:|:-:|:-:|:-:|:-:|:-:|---|
| 0  | 0 | 0 | 1 | 0 | 0 | 2,00 | Modérée (100 %) |
| 1  | 0,100 | 0,250 | 0,450 | 0,150 | 0,050 | 1,80 | Modérée (45 %) |
| 2  | 0,208 | 0,261 | 0,286 | 0,161 | 0,085 | 1,65 | Modérée (29 %) |
| 3  | 0,287 | 0,237 | 0,223 | 0,153 | 0,100 | 1,54 | Sain (29 %) |
| 7  | 0,421 | 0,194 | 0,162 | 0,127 | 0,097 | 1,29 | Sain (42 %) |
| 14 | 0,473 | 0,189 | 0,148 | 0,109 | 0,080 | 1,13 | Sain (47 %) |
| 30 | 0,489 | 0,190 | 0,145 | 0,103 | 0,074 | 1,09 | Sain (49 %) |
| ∞ ($\pi^*$) | 0,489 | 0,190 | 0,145 | 0,103 | 0,074 | 1,08 | Sain (49 %) |

**Autres indicateurs pour ce patient :**

* Risque de passer par l'état Critique : **26,6 %** d'ici 7 jours, **38,0 %** d'ici 14 jours, **56,5 %** d'ici 30 jours.
* Temps moyen avant le retour à l'état Sain : **8,75 jours**.
* Convergence ($d_{TV} < 10^{-3}$) atteinte après **29 jours**.

**Propriétés du modèle de référence :** irréductible, apériodique, régulière ($P^2 > 0$), aucun état absorbant.

| | Sain | Légère | Modérée | Sévère | Critique |
|---|:-:|:-:|:-:|:-:|:-:|
| $\pi^*$ | 0,4892 | 0,1895 | 0,1447 | 0,1025 | 0,0741 |
| Temps moyen de retour $1/\pi^*_i$ (j) | 2,04 | 5,28 | 6,91 | 9,75 | 13,50 |
| Temps moyen pour atteindre Sain (j) | 0 | 5,80 | 8,75 | 11,40 | 13,09 |

---

## 6. Interprétation des résultats

* $\pi_j(n)$ est une **probabilité**, pas une certitude : « 42 % Sain à J+7 » signifie que, parmi un
  grand nombre de patients *statistiquement semblables* partant de l'état Modéré, environ 42 % seraient
  sains au 7ᵉ jour.
* L'**état le plus probable** peut avoir une probabilité faible (29 % à J+2) : il faut lire la
  **distribution entière**, pas seulement son mode.
* La **gravité attendue** $E[X_n]$ résume la distribution en un nombre (utile pour comparer des
  patients ou des scénarios), mais suppose que l'écart entre deux niveaux successifs est le même.
* Quand $n$ grandit, $\pi(n) \to \pi^*$ **quel que soit l'état initial** : au-delà de l'horizon de
  convergence (≈ 1 mois ici), la prédiction individuelle n'apporte plus d'information sur le patient.
  Les prédictions sont donc **surtout informatives à court terme**.
* Pour une chaîne irréductible, tout état est visité un jour avec probabilité 1 : seul le
  **risque à horizon fini** $P(T_c \le n)$ a un sens clinique.

---

## 7. Vérification de l'implémentation

* **Formules fermées** (tests unitaires) : pour la chaîne à 2 états
  $P = \begin{pmatrix} 1-a & a \\ b & 1-b \end{pmatrix}$ :
  $\pi^* = \big(\tfrac{b}{a+b}, \tfrac{a}{a+b}\big)$, $p^{(n)}_{00} = \tfrac{b}{a+b} + \tfrac{a}{a+b}(1-a-b)^n$,
  temps moyen d'atteinte $1/b$ ; tous retrouvés numériquement.
* **Chapman–Kolmogorov** : $P^7 = P^3 P^4$ vérifié.
* **Théorème de Kac** : $1 + \sum_j p_{0j} m_j = 1/\pi^*_0$ vérifié.
* **Monte-Carlo** : simulation de milliers de trajectoires ; les fréquences empiriques convergent vers
  $\pi(0)P^n$ (écart de l'ordre de $1/\sqrt{N}$) — visible dans l'onglet « Vérification Monte-Carlo ».
* **Consistance de l'EMV** : sur une trajectoire simulée de 200 000 pas, $\max|\hat P - P| < 0{,}02$.

---

## 8. Hypothèses et limites du modèle

**Hypothèses**

1. **Propriété de Markov** : l'avenir ne dépend que de l'état présent, pas de l'historique
   (durée de la maladie, nombre de rechutes…).
2. **Homogénéité temporelle** : les $p_{ij}$ ne changent pas au cours du temps (pas d'effet d'un
   traitement débuté en cours de suivi, pas de saisonnalité).
3. **Homogénéité de la population** : la même matrice s'applique à tous les patients (l'âge, le sexe,
   les comorbidités ne sont pas pris en compte).
4. **Temps discret** : l'état est relevé une fois par jour ; les changements intra-journaliers sont ignorés.
5. **États discrets et observables sans erreur** : l'état attribué par le clinicien est supposé exact.

**Limites**

* La matrice de référence est **synthétique** ; l'application **n'est pas un dispositif médical** et
  ses résultats n'ont **aucune valeur clinique**.
* Les estimations sont **imprécises** pour les états rarement observés (erreur type élevée quand $n_i$ est petit).
* L'absence de mémoire est une simplification forte (un patient qui sort de réanimation n'est pas
  comparable à un patient qui y entre).
* Le décès (état absorbant) et les sorties d'étude (censure) ne sont pas modélisés.
* Les observations non consécutives (trous de plus d'un jour) sont ignorées par l'estimateur.

**Extensions possibles** : chaînes d'ordre 2 (mémoire de deux jours), matrices par sous-groupe de
patients (âge, pathologie), chaînes non homogènes $P(t)$, état absorbant « Décès » avec matrice
fondamentale $N = (I - Q)^{-1}$, chaînes de Markov cachées (états non directement observés, constantes
vitales comme observations), tests d'adéquation (rapport de vraisemblance d'Anderson–Goodman).
