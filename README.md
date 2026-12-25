# Caserne Augereau VR — scène aux dimensions réelles

Scène de réalité virtuelle pour smartphone placé dans un casque : la caserne Augereau (6 rue Louis Beaunier) reconstituée à l'échelle d'après la vue satellite (place d'armes et monument, bâtiments A à F, jardins, parkings, mur d'enceinte, porche traversant de 5 m × 3 m dans le bâtiment est, au nord-est de la statue).

On marche réellement dans la vraie caserne : la position est suivie par la caméra du téléphone (WebXR « immersive-ar », ARCore), et la scène virtuelle se superpose à la scène réelle.

## Jouer

Ouvrir `index.html` dans **Chrome sur Android** (avec « Google Play Services pour la RA »), en **https** et directement (pas dans une page intégrée), par exemple via GitHub Pages.

- **Départ** : côté nord de la statue (dos au bâtiment A), dans son axe, à 7 m de son centre (≈ 5,7 m du pied du socle), le regard sur la statue.
- **Marcher** : marcher pour de vrai, ou toucher l'écran pour avancer / s'arrêter.
- **Recaler** : deux touchers rapides (revient au point de départ, regard vers la statue).
- **Arme** : apparaît quand un objet passe à moins de 50 cm devant la caméra (carte de profondeur ARCore).
- **Petite vidéo de la caméra** en haut à droite de chaque œil.
- **Calage par la caméra** : regarder vers ses pieds → panneau → « Calage par la caméra » : l'image de la caméra s'affiche en grand avec les arêtes des bâtiments virtuels en jaune ; corriger la rotation (0,5°), le décalage (20 cm) et l'échelle (1 %, mémorisée).
- **Aperçu à l'écran** : ZQSD / WASD, souris, Maj pour courir, R retour, C calage.

Le plan a été relevé sur une vue satellite : dimensions à ± 10 %, à corriger sur place avec le calage.

## Manifestation et gendarmes mobiles

Les personnages sont des humains **MakeHuman** générés dans Blender avec l'extension **MPFB 2** : morphologie (sexe, âge, origine, corpulence), peau, yeux, sourcils, cils, cheveux, vêtements et chaussures de la bibliothèque MakeHuman.

- `blender/mpfb_people.py` → `people.json` + `people_atlas.webp` : manifestants, banderole et acteurs animés.
- `blender/gendarmes.py` → `gendarmes.json` + `gendarmes_atlas.webp` : corps MakeHuman en tenue bleu nuit sous les protections modélisées à la main.
- `blender/mpfb_lib.py` contient le code commun. Il :
  - remet chaque humain dans une pose de repos commune ;
  - transfère les poids vers le squelette de la scène (16 os) ;
  - réduit les maillages ;
  - regroupe toutes les textures MakeHuman dans un atlas WebP ;
  - calcule l'occlusion ambiante dans Cycles, enregistrée dans les couleurs de sommets.
- `blender/clips.py` contient les animations.

Pour les régénérer :

```
pip install bpy        # Blender en module Python (Python 3.13)
# extension MPFB 2 (https://github.com/makehumancommunity/mpfb2, src/mpfb) installée dans extensions/user_default/mpfb
# ressources MakeHuman CC0 : makehuman_system_assets_cc0.zip (files.makehumancommunity.org) dans le dossier de données de MPFB
python blender/mpfb_people.py -- people.glb
python blender/gendarmes.py -- gendarmes.glb
# puis gltfpack (-cc) et conversion du .glb en .json (glTF à tampon intégré) ; les atlas .webp sont écrits à côté du .glb
```

Licences :
- Les ressources MakeHuman (maillage de base, peaux, vêtements, cheveux) sont sous licence CC0.
- Le code de MPFB (GPL) sert seulement à la génération et n'est pas distribué avec le jeu.

Dans la scène, environ 200 manifestants occupent le nord de la place d'armes, face à une ligne de 36 gendarmes et à deux fourgons ; les pancartes et les bras levés se balancent.

### Émeute animée

Le script crée aussi dix corps « acteurs » partageant un squelette (16 os) et cinq animations exportées en pistes NLA : `cheer` (bras levés), `fist` (poing levé), `throw` (lancer de pierre), `smash` (coup de barre ou de pioche à deux mains) et `kick` (coup de pied). Dans la scène, une cinquantaine de manifestants les jouent :

- au premier rang, une douzaine lancent des pierres qui rebondissent sur les boucliers des gendarmes ;
- dans la foule, d'autres lèvent les bras ou le poing ;
- à l'ouest de la foule, un groupe casse une voiture (barres de fer, coups de pied, un manifestant saute sur le toit) : la voiture tremble, du verre vole ;
- devant le bâtiment B, deux manifestants attaquent la façade à la pioche et deux autres la porte et le mur à coups de pied : trous dans l'enduit, porte enfoncée, gravats.

## Graphismes calculés dans Blender

- **Éclairage précalculé** (`lm-atlas.jpg`, `lm-ground.jpg`) : Cycles calcule le soleil, la lumière du ciel, les ombres portées (bâtiments, arbres, voitures, foule, gendarmes) et la lumière renvoyée. La page range chaque face dans un atlas (coordonnées `uv1`, recalculées à l'identique à chaque chargement) ; le sol utilise une vue de dessus. Les surfaces fixes passent alors en matériau non éclairé + carte d'éclairage, plus beau et moins coûteux pour le téléphone. `?nolm` dans l'adresse désactive l'éclairage précalculé.
- **Ciel** (`sky.jpg`) : panorama équirectangulaire, ciel physique et nuages procéduraux (`blender/sky.py`).
- **Platanes** (`trees.json`) : trois arbres (tronc tacheté, branches, houppier en touffes) avec occlusion ambiante (`blender/trees.py`).
- **Voitures** (`cars.json`) : berline, citadine, break et fourgon, carrosserie teintée voiture par voiture (`blender/cars.py`).
- **Personnages** (`people.json`, `blender/people.py`) : visages (yeux, sourcils, bouche, nez), mâchoire, coiffures en volume, barbes, queues-de-cheval, casquettes à visière, bonnets à revers ; corps plus réalistes (épaules, biceps, cuisses, mollets, talons) ; semelles, ceintures, cols, fermetures, grain du tissu et genoux de jean usés.
- **Voiture en cours de casse** (`wreck.json`, `wreck_albedo.webp`, `wreck_rm.webp`, `blender/wreck.py`) : une berline rouge métallisée.
  - **Forme** : carrosserie construite par sections lissées, passages de roue creusés par booléen.
  - **Dégâts** :
    - toit enfoncé, portières et coffre cabossés, coin avant écrasé ;
    - capot plié et soulevé sur un compartiment moteur noirci ;
    - pare-chocs arraché qui pend, rétroviseur arraché ;
    - vitres latérales brisées avec des débris de verre sur les bords, pare-brise et lunette étoilés ;
    - phare cassé, pneu crevé.
  - **Détails** : jantes à cinq branches, pneus sculptés, disques et étriers de frein, phares, feux, clignotants, calandre, plaques d'immatriculation, poignées, essuie-glaces, antenne, échappement, sièges, tableau de bord et volant.
  - **Textures** : un atlas UV calculé texel par texel à partir de la position, de la normale et de la pièce, cuites par Cycles. Il contient :
    - les joints de portières, la baguette et la trappe à carburant ;
    - des rayures, dont une rayure à la clé, et des éclats jusqu'à l'apprêt ;
    - la poussière et des traces de semelles sur le toit ;
    - la suie autour du moteur en feu ;
    - l'occlusion ambiante.
  - **Rendu dans la page** : matériau physique, avec la rugosité et le métal tirés de la texture et les reflets du ciel sur la peinture.

- **Façades et toits** (`tex/fa-*.jpg`, `tex/rf-*.jpg`, `blender/textures.py`) : une travée de façade modélisée en 3D (encadrement et clé en pierre, appui, bandeau d'étage, fenêtre à petits bois, rideaux, volets à lames), tuiles canal et ardoises en relief, photographiées en vue orthogonale avec Cycles ; le mur nu garde exactement la couleur d'origine, l'éclairage précalculé reste valable.
- **Sols** (`tex/gr-*.jpg`) : gravillons de la place d'armes, enrobé avec granulats et fissures, cour, dalles des trottoirs ; variation à grande échelle dans la page pour casser la répétition ; bordures en granit ; marquages routiers et passages piétons, taches d'huile, piétinement sous la foule, traces de pneus, flaques qui reflètent le ciel.
- **Gendarmes mobiles** (`gendarmes.json`, `blender/gendarmes.py`) : tenue de maintien de l'ordre complète (casque à visière transparente, liseré, pivots, jugulaire et couvre-nuque ; plastron et dossière, épaulières, protège-bras, coudières, gants coqués, cuissards, genouillères, jambières, rangers ; ceinturon, sac du masque à gaz, radio et micro d'épaule) ; inscriptions GENDARMERIE au dos, sur la poitrine et le casque, écusson, drapeau et matricule ; bouclier en polycarbonate cintré qui reflète le ciel. Cinq variantes : bouclier et bâton bas, bouclier et bâton levé, chef de groupe (radio, visière relevée, brassard), tireur LBD 40 et grenadier avec lanceur Cougar au second rang. Respiration et léger balancement ; version allégée au-delà de 14 m ; liseré de lune la nuit.
- **Agression au porche** : toutes les minutes, un passant arrive du sud le long du bâtiment C et s'arrête près de la sortie ouest du porche, son téléphone à la main. Un groupe de quatre, vêtu de sombre et le visage couvert, traverse le porche d'est en ouest et le frappe. Il tombe en arrière, reçoit des coups de pied au sol, puis le groupe repart en courant par le porche ; la personne reste à terre ; deux lampadaires éclairent l'endroit la nuit. Trois passants servent tour à tour : une victime reste au sol deux minutes et n'est remplacée que hors du regard (animations marche, course, garde, coups, chute et position au sol dans `blender/people.py`).
- **Mobilier urbain** (`furniture.json`, `blender/furniture.py`) : lampadaires en fonte à lanterne (tour de la place d'armes, plus deux près des casseurs du mur et de la voiture), bancs à lattes de bois tournés vers la place avec leur poubelle, poubelles renversées par les manifestants (sac éventré, papiers, bouteilles, canettes, emballages) ; occlusion ambiante et ombre de contact au sol, obstacles pour la marche.
- **Fumées et feu** (`tex/smoke.png`, `blender/smoke.py`) : bouffées volumétriques rendues dans Blender ; gaz lacrymogène autour des grenades, fumigènes rouges dans la foule, voiture en feu (flammes et fumée noire), poussière à chaque coup sur le mur.
- **Nuit** (bouton ☀ Jour / ☾ Nuit sur l'accueil, en haut à droite de l'aperçu, touche N, ou « Passer en nuit » dans le panneau du casque ; `?nuit` dans l'adresse) : ciel étoilé avec lune, clair de lune bleuté sur toute la scène (y compris l'éclairage précalculé), lumière chaude des lampadaires calculée au pixel avec halo autour des lanternes, une fenêtre sur trois environ allumée sur tous les bâtiments (lumière chaude ou blanche, parfois la lueur bleue d'une télévision), lueur vacillante de la voiture en feu, fumigènes rouges qui éclairent la foule, gyrophares bleus des fourgons. Le choix est gardé pour la prochaine fois.
- **Compression** : les modèles (`people.json`, `trees.json`, `cars.json`, `wreck.json`, `furniture.json`, `gendarmes.json`) passent par gltfpack (meshopt + quantification), environ 4 fois plus légers ; la page les décode avec `MeshoptDecoder`. Conversion : `gltfpack -i x.glb -o y.glb -cc -kn -km -ke -kv -vtf` puis `node blender/glb2json.js y.glb x.json`.

Pour recalculer l'éclairage après une modification de la scène :

```
python3 -m http.server 8765 &                 # depuis ce dossier
node blender/export_bake_scene.js             # Playwright : exporte bakescene.glb (surfaces + obstacles)
python blender/bake_light.py -- bakescene.glb . 48 2048 2048
```
