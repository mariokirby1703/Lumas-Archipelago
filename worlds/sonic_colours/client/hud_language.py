LANGUAGES = 'efgisj'

# The overlay uses the verified Latin keyboard atlas in every UI language.
# Japanese labels use romaji; native item/player/song names are not translated.
LABELS = {
    'e': ('Received', 'Sent', 'from', 'to', 'Found your own', 'NOW PLAYING:'),
    'f': ('Recu', 'Envoye', 'de', 'a', 'Vous avez trouve votre objet :', 'MUSIQUE:'),
    'g': ('erhalten', 'gesendet', 'von', 'an', 'Dein eigenes', 'AKTUELLER SONG:'),
    'i': ('Ricevuto', 'Inviato', 'da', 'a', 'Hai trovato il tuo oggetto:', 'IN RIPRODUZIONE:'),
    's': ('Recibido', 'Enviado', 'de', 'para', 'Encontraste tu objeto:', 'REPRODUCIENDO:'),
    'j': ('Uketori', 'Soushin', 'kara', 'e', 'Jibun no item o hakken', 'SAISEICHU:'),
}


def labels(language='e'):
    values = LABELS.get(language, LABELS['e'])
    return dict(zip(('Received', 'Sent', 'from', 'to', 'own', 'music'), values))


def from_header(word):
    language = word >> 16
    if word & 0xffff != 90 or language >= len(LANGUAGES):
        raise ValueError('Unsupported HUD language/header')
    return LANGUAGES[language]


def player_line(language, kind, player):
    word=labels(language)['to' if kind=='Sent' else 'from']
    return player+' '+word if language=='j' else word+' '+player


def message_parts(language, kind, item, player, own=False):
    words=labels(language)
    # Each first line has an item and either a prefix or a suffix.
    if own:
        if language=='g':return words['own']+' ',item,'','gefunden',False
        if language=='j':return 'Jibun no ',item,'','o mitsuketa',False
        return words['own'],'','',item,True
    second=player_line(language,kind,player)
    if language=='g':return '',item,' '+words[kind],second,False
    if language=='j':
        return '',item,' o '+('okutta' if kind=='Sent' else 'uketotta'),second,False
    punctuation=' : ' if language=='f' else ': ' if language in ('i','s') else ' '
    return words.get(kind,kind)+punctuation,item,'',second,False
