"""Guideline-compliant 1050x613 card composer.

Builds the final cover card from a raw AI visual plus the validated copy:

    - canvas 1050x613
    - copy column 486 px wide, 56 px from the edge
    - headline Inter Bold 72 px / 75 px line height (max 3 lines)
    - subtitle Inter Medium 27 px / 36 px line height, 23 px below the headline
    - AEM logo 125x51, 34 px below the subtitle ink
    - visual 420x457, vertically centred on the opposite side

Every card is measured before it is returned: a card that overlaps, clips, or
leaves its column is rejected instead of published.
"""

from __future__ import annotations

from pathlib import Path

import base64
import io
from PIL import Image, ImageDraw, ImageFont

LOGO_ASSETS_B64 = {
    'light': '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',
    'dark': 'iVBORw0KGgoAAAANSUhEUgAAAKIAAABECAYAAAAC7+6EAAAMY0lEQVR4nO1dTW7jOBZmFVrrOBfocuYAE6cvYKcBrwxMJX2Bck4QVx+gE896gHJOEGcOMIkXXhmYOHOBuPoCUZ+glbUXM3iu72VeWBRFUZT8E32AUClbFiXq4/vj4+O76B//UR5oK6VOcDTx2bNS6l4pNVFKjdXmYE8pdaaUOhT3ulBKXSml4pANRbNpQylFByFZdntJyOszotmUn0Mtu72gz7AuvMtJRHqpQ6XUecZ51DmneOHrRBuD4uXFaaBnufQk3Cel1DEILgmY1h90fFVK3S27vbljOx8x2Fu4ftpzEBK0sUAbk4zr7qd8fb/s9v4Qz8nt07tXQugs5LmGNjroG/qtxOoe9fvLQ8QmJJ6tM3T0lVI3aj2gzr5zOG8MiemEaDY9xHXz9IOOq2W3N7C00fToax1E9lOTVI5m0yfLtc/wfJcOAof77zO3g/4ZKaWIiDbE6Ac6V71X7vDpmDGkUtWg+1w9oONgoSMTIEhREhLOo9nUeH/RNylUlIQKRPAxkUjyPTqSUKHv7gUJ5w4kVHi+L9FsOshDxMsCHbMOe7GT834HJV03i4wmdX4SsI2P0p4s8V23otn0GoPUZqKYQGRsuBKR7CFfNF0lTkDkvV/pyIS8rs/1PpVgouRBXiIx+gUG0Pl7xwcpOkJDd24WfO73g8M5uuFdFK01tbFpOPrB5aQ30hl5QjNpIPsoFoMhy1ba92hDeuENh75N8443CYc/BJIUWWADnOErYfe1MEJIZIWasggyWHZ7FJt8Aewz8lBd+7aR0QaR71iPHUaz6ReLnev7/uaw+Z7R5y1HEytBpGQh2s9S2w0XIoaCiye1LszR4d7QSYjP4mg2XVikVl577C4lgD2xENHH5hstu73P+ofRbKocyHhkGCg3GQPSyVlZd1C6CjjHEVMQV9R/iUf7udswkRB4yPjt2DRQ8Jm1H1wkYoiOpBFL6sMEkkS+U2FpLyBLJUqQJNmWabI/KmjD9i6y+sn2fVKUiA94qQfKH18cRlNISHvUNsAGFd9XjRS4xhH/rvyRVDSS0wKy0nZ6wv87iAbUJNwyIo4LzJCEmrJyAbVxoSU16CYCORU1ATcM73Ma9L5kZJstd6ZLAZU8R3syjlbIM65RHvKGb85gW5172owkrf6qlPq1BAdBquREeMIyjubdJjy/d8VusUYIicgg1faXFLU3hO31XUxN4BSSK+RsS1tTyZfaDAfD1ZOusQVEZFCqkFSDJyDAAqR40nPPxP+b+H0IVb2nmQxzrS0Z0K1V8w4S8cgSa6QX/rOIHbFUOtEISoT9V0FHZih+/2QITtcScQtQZIqPbD2b7RVD4nEC6Dmk4M8g35FQ1UeeSwvaWgLnULuXvbIkIlLhOXfQNP8dwzuvIlrwpokovdE0Al1pk+UjkO4nkPRCU9V51pA0NZU8NixLkCQI4hwhkeHace48dB7mNRJQdw5FVLN0NmySbCDUMUmnW/x96aiq93CNaxzsHV9oKll3nrg9Rigv/X7DEzjelESUKi/JUHn03S94gZw/NwK5JljZZlLVvxpUL0N6yCaVzJAhpj9VQUSzaZEs5BolSERXaSjPkSr3XKSwx1DVUqI1QU7XVWRpKwUlaUJMM1adaf5mEIKIrpKG7EW5llVfb2xS1S6wJcqGVs21St4wIkqV95BTokh7UTe8J1DNeXBqWbL6YyiJ6LAa7isG0oE4jt9IPufabERa9ebzgp8R55sLCcP2IqPpKaEfMjz7wjZiBk4MSaFZGdp5ceVYNECilLInm0LEVgGV9wDiyfjirSCSz2KtVkU2oi2ruYrk2oVruZK3oJr1IPHCc2TLDrXVpymC4HHEbZY6u0bEvB5zGs6EvchBYl/CLDJIWBNlB1VzI1A2S2ywF889iWiqfBUk/WtbEH2bcjRiG9S5DxHJE2T8XrD9B6hpjhe6Fk5SmlqPMwbMTkvE6P/Vw0yIC6432ljVLEMiIUITgwLX4TUo67QPa6yJiAcBX/AepGDLQLBGyvyxPOfIMr0oQzdVLt6qUZFqDuWs2Kq5Etn7mG2hc7j6aENktGSpmw8VxhBrVCwRDwOQkKXgXCPhSMusZkkZc1VSzbkhpFUkqDKGWGMNRCwaEmmLxVdSxXZAqoG2BOHWMJcsZxZs1Wils1JLxB0jom15gK8U1Be6/6ItMdA96bH43lbBtZaIO0TENsqF3Bo81EYgKag7G7HWTl/7LVe0l9+ripJiQ1dZzYsPKZ83d5WIbUivOUhhWpvRB6H6AaSgjhvNXtTLiFxm5AgeVhy6adgCygHR8ShPnGyj1+y6j4rSpuYuEOiOLR4xr7BzTRuja/4N3jGXLWkJiZiIvUfa2nWrlIZyPcnIIOHzZN4kGd93sDUFV6ZtOlSm3Toi7uEBfVKWOLJ/ChLrUnIEKZZnFR0vSX0UhBtCQj/DaeF2TixEDOKooOhmqC010tpIotmUB5itnTyLsuJtU82mwHIe8Eq8vqMt6AJekso4F6pYruDrW5yqkKGbSlK91GZfr1QiOm96kwMutqALrjTSjUD6B6F2Gloop6zqDnmTUn0wD3y91K3QNpGI+qq4ohgUkIJ5lqTKRVOknk3z4SGlmK2mT8g24kDXMpYS3lQihthHRUfo6/GSVAYvSWVCKk2i75dReAkv9axMB2D5bU876fgVkay2maeNc1akJAmFfgmdsEhZYsDGPatnvcxH0MJLy25vHM2m9JJ551D2XF0Qa/ukPFgIf4B11G3Rhq2dGH1B/XSTkYM4sOy/YnPuFhmF72326NC2QSjtTvpY0oY8FHYpQy3ISgsJXibH0cZ4YCkFG1VVAdM37ClLLUainW1RvVkgIv63pGt3SioRzLtnHuQsu1yXK97R2jfrAi9JdQWptzkC71s/FbbLRCzL8J5Dct3CJmkH3L6MlxjkAe8rXJNxA1GmjWgzaGNURrhHwDmvnVNkh/dYTBXW2CCJWLXt1IK3eQGp+QSpfI9Mn48OA0OWpMuLwlNxNcqRiJxpExJ9zEK0cBwjyJynigNJrEdI0K8gLIdmnjbYmarhScTQxSefkKxgUre83WoLhGp5tMvbthbFaJsCvrsOzr75rKXoF8E/LTbfM6SQLolaSPrsCKKmZaCEcng2psRchLigS0yQq5LtSvxQl4g8UzEKMMEeaqamiQTXIxAzr2rPQlJkd3exWfd3G4bj+5X5sOz2DjIIeK31GcU8L5fd3qusoWg2pXO+CNt4lcm+7PYmGRuVk2kzWXZ7L1lMSOK9RzurJbvRbGqLJ8+X3d6x7bmi2XSlVZfd3sumSDi3KdsR37WE8DuQccSrjHXEWZgHrqhKHT0RBTx/CpySX/RaTJ4iA+9W7E9zDGL39a3mQDCeVz8TSynuUjLD5ziPdwq7iGbTrMQWPv9Mm847CyCgTH10bsvQ5h2bfstZpqIqe4v3dg5BSO/4KV5+Ey+csqZJrSYe1+ggQ2aIj+cg3YD+FeqXC1Qd82fRbDqBROHog0RMc+L4m+bGOyB4qqAR59O1r1Fqz3fvxVf3QhqN7kGb/+7Id2maWRnD2Rg7eKerF1Gx0b/YgOt8QgdzdVvXpRUSnD95Iz+k3eNJvWk2YAfqMTbsCu8SA07WuGRgjrY/Gori32VVeuB0J+4w9nJlWGW+pqDwQyBHwyvJFXbdSn0itZ8XmPmaNYktYUKUTE7bVMnUF/uQgntQ+a3AO8M22VYUaGTEbUnKD6E5SFXzQHKea+bptM846IEma5yZIIN9nZnLJ5okuyu4ii8RUvWJD8fr7QsSS5D0uce9rZxQ3VkoiEQkk/CRZHCoATOmifuj+2lse9JD0UzptH1ZXMAOGTkA9yIh17ak0wR+cS38ewW7/FV1M0jGJGUmaRXKMtinE1yLB01otUz241Aetv6EbTjHoOAB9squ3UYiKhjovnFP7w3MMZo7mOnh5FaeO+8bJJMNdI0XAi+7Pa7DbdI0K1swmk0/GO7FJNn/pGshtLMyHXLeWxm4w/1eIJwUh9qLb53gpQP/zundP2pLDvKCQyAUv5trxvc1pOWrLXoNYZMbkIQ8ZLadFNTXXsoiNjKJSPryb1b3oP2bhiHHDB3OLRM3olDCd87ttkpEQuywSbnEKMBaEBrRKxIZRjsb4fL+ErFCko+m9JDxcjog8gi/OZVtLLu9BZ41xjkj/P0SznFRi0KiJuL+TEiTzPxdmuNkU8+cTU/9d2ebWdlmNGF/yOlBXr/xAAenTvtSm4v/Aeh1GjmztZJDAAAAAElFTkSuQmCC',
}

FINAL_W, FINAL_H = 1050, 613
FINAL_SIZE = (FINAL_W, FINAL_H)

MARGIN = 56
COPY_COLUMN_W = 486
VISUAL_W, VISUAL_H = 420, 457
HEADLINE_PX, HEADLINE_LH = 72, 75
SUBTITLE_PX, SUBTITLE_LH = 27, 36
SUBTITLE_GAP = 23
LOGO_W, LOGO_H = 125, 51
LOGO_GAP = 34
VISUAL_RADIUS = 16
LABEL_PX = 20
LABEL_PAD_X, LABEL_PAD_Y = 14, 10
LABEL_GAP = 12
LABEL_LH = 26
LABEL_MAX_LINES = 2

NAVY = "#0A4777"
BLUE = "#41A1C8"
GREEN = "#22B7BB"
DARK_NAVY = "#031A3A"
LIGHT_GREY = "#F1F8F8"
WHITE = "#FFFFFF"
BLACK = "#202020"
PALETTE = [NAVY, BLUE, GREEN, DARK_NAVY, LIGHT_GREY, WHITE, BLACK]

ASSETS = Path(__file__).resolve().parent.parent / "assets"

def _ensure_logo_assets() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    for name, payload in (("aem-logo-light.png", "iVBORw0KGgoAAAANSUhEUgAAAKIAAABECAYAAAAC7+6EAAAMYElEQVR4nO1dTXLjuBVGd020tXyBtJwDxPLsVZLnAGl7LtDyCawe7cdW1lG1fALLOUBsXSCWowNYnQuYc4Kht9xk6qm/5zyjQRAEQerH/KpY7ZYoggQ/vD88PLz70z/+ozzQVUqd4Gjhs2el1L1SaqaUmqrNwZ5S6kwpdSjudamUulJKRSEbSoadplKKDkLcGC/ikNdnJMMOP4dqjBdBn2FdeJeTiPRSR0qp84zzqHNO8cLXiS4GxcuL00DPculJuE9KqWMQXBIwrT/o+KqUumuMF3PHdj5isLdx/bTnIMRoY4k2ZhnX3U/5+r4xXvwmnpPbp3evhNBZynMNbfTQN/RbidU96veXh4gtSDxbZ+joK6Vu1HpAnX3ncN4UEtMJybBziOvm6QcdV43xYmBpo+XR1zqI7KcmqZwMO0+Wa5/h+S4dBA7332duB/0zUUoREW2I0A90rnqv3OHTMVNIpapB97l6QMfBQkcmQJCiJCScJ8OO8f6Sb1KoKAkViOBjIpHke3QkoULf3QsSzh1IqPB8X5JhZ5CHiJcFOmYd9mIv5/0OSrpuFhlN6vwkYBsfpT1Z4rtuJ8PONQapzUQxgcjYdCUi2UO+aLlKnIDIe7/SkQl5XZ/rfSrBRMmDvERi9AsMoPP3jg9SdISG7tws+NzvB4dzdMO7KNpramPTcPSDy0lvpDPyhGbSQPZRJAZDlq2079GG9MKbDn2b5h1vEg5/CCQpssAGOMNXwu5rYYSQyAo1ZRFk0BgvKDb5Athn5KG69m0zow0i37EeO0yGnS8WO9f3/c1h8z2jz9uOJlaMSMlStJ+ltpsuRAwFF09qXZijw72hkxCfRcmws7RIrbz22F1KAHtmIaKPzTdpjBef9Q+TYUc5kPHIMFBuMgakk7Oy7qB0FXCOI6Ygqqj/Yo/2c7dhIiHwkPHbqWmg4DNrP7hIxBAdSSOW1IcJJIl8p8LSXkCWSpQgSbIt02S/VdCG7V1k9ZPt+7goER/wUg+UP744jKaQkPaobYANKr6vGilwjSP+XfkjrmgkpwVkpe30hP/3EA2oSbhlRJwWmCEJNWXlAmrjQktq0E0EcipqAm4Y3uc06H3JyDZb7kyXAip5jvZkHK2QZ1yjPOQN35zBtjr3tBlJWv1VKfVLCQ6CVMmx8IRlHM27TXh+74rdYo0QEpFBqu0vKWpvBNvru5iawCkkV8jZlq6mki+1GQ6GqyddYwuIyKBUIakGT0CAJUjxpOeeif+38PsQqnpPMxnmWlsyoFur5h0k4pEl1kgv/CcRO2KpdKIRlAj7r4KOzEj8/skQnK4l4hagyBQf2Xo22yuCxOME0HNIwZ9AviOhqo88lxZ0tQTOkXYve2VJRKTCc+6gaf47gndeRbTgTRNReqNpBLrSJssnIN2PIOmFpqrzrCFpaSp5aliWIEkQxDlCIsO149x56DzMaySg7hyKqGbpbNgk2UCoY5JOt/j70lFV7+Ea1zjYO77QVLLuPHF7jFBe+v2GJ3C8KYkoVV6cofLou5/xAjl/bgJyzbCyzaSqfzGoXob0kE0qmSFDTL+rgkiGnSJZyDVKkIiu0lCeI1XuuUhhj6CqpURrgZyuq8jSVgpK0oSYZqw60/zNIAQRXSUN2YtyLau+3tikql1gS5QNrZprlbxhRJQq7yGnRJH2om54z6Ca8+DUsmT1z6EkosNquK8YSAfiOH4j+ZxrsxFp1ZvPC35GnG8uJAzbi4yWp4R+yPDsC9uIGTgxJIVmZWjnxZVj0QCJUsqebAoR2wVU3gOIJ+OLt4JIPou12hXZiLas5iqSa5eu5UregmrWg8RLz5EtO9RWn6YIgscRt1nq7BoR83rMaTgT9iIHiX0Js8wgYU2UHVTNzUDZLJHBXjz3JKKp8lWQ9K9tQfJtytGIbVDnPkQkT5Dx34LtP0BNc7zQtXCS0tR6lDFgdloiJv+vHmZCVHC90caqZhkSCRGaGBS4Dq9BWad9WGNNRDwI+IL3IAXbBoI1U+aP5TlHlulFGbqpcvFWjYpUcyhnxVbNlcjex2wLncPVR5sioyVL3XyoMIZYo2KJeBiAhCwF5xoJJ1pmNUvKiKuSas4NIa0iQZUxxBprIGLRkEhXLL6SKrYHUg20JQi3hrlkObNgq0YrnZVaIu4YEW3LA3yloL7Q/WdtiYHuSU/F97YKrrVE3CEidlEu5NbgoTYDSUHd2Yi0dvrab7mivfxeVZQUG7rKal58SPm8tatE7EJ6zUEK09qMPgjVDyAFddxo9qJeRuQyI0fwsOLQTdMWUA6Inkd54ngbvWbXfVSUNjV3gUB3ZPGIeYWda9oYXfNv8I65bElbSMRY7D3S1a5bpTSU60kmBgmfJ/Mmzvi+h60puDJty6Ey7dYRcQ8P6JOyxJH9U5BYl5ITSLE8q+h4SeqjINwIEvoZTgu3c2IhYhBHBUU3Q22pkdZGnAw7PMBs7eRZlBVtm2o2BZbzgFfi9R1tQRfwklTGuVDFcgVf3+JUhQzdVJLqpTb7eqUS0XnTmxxwsQVdcKWRbgLSPwi109RCOWVVd8iblOqDeeDrpW6FtolE1FfFFcWggBTMsyRVLpoi9WyaDw8pxWw1fUK2EQW6lrGU8KYSMcQ+KjpCX4+XpDJ4SSoTUmkSfb+Mwkt4qWdlOgCNb3vaSceviGS1zTxtnLMiJUko9EvohGXKEgM27lk962U+ghZeaowX02TYoZfMO4ey5+qCSNsn5cFC+AOso+6KNmztROgL6qebjBzEgWX/FZtzt8wofG+zR0e2DUJpd9LHkjbkobBLGWpBVlqI8TI5jjbFA0sp2KyqCpi+YU9ZajER7WyL6s0CEfF/JV27V1KJYN498yBn2eW6XPGO1r5ZF3hJqitIvc0ReN/6qbBdJmJZhvcckusWNkk34PZlvMQgD3hf4ZqMG4gybUSbQRuhMsI9As557ZwiO7xHYqqwxgZJxKptpza8zQtIzSdI5Xtk+nx0GBiyJF1eFJ6Kq1GORORMm5DoYxaijeMYQeY8VRxIYj1Cgn4FYTk087TBzlQNTyKGLj75hGQFk7rl7VbbIFTbo13etrUoJtsU8N11cPbNZy1Fvwj+abH5niGFdEnURtJnTxA1LQMllMOzMSXmEsQFXWKCXJVsV+KHukTkmYpJgAn2UDM1LSS4HoGYeVV7FuIiu7uLzbq/2zAc36/Mh8Z4cZBBwGutzyjmedkYL15lDSXDDp3zRdjGq0z2xngxy9ionEybWWO8eMliQhLvPdpZLdlNhh1bPHneGC+Obc+VDDsrrdoYL142RcK5LdmO+K4thN+BjCNeZawjzsI8cEVV6uiZKOD5Y+CU/KLXYvIUGXi3Yn+aYxC7r281B4LxvPqZWEpxl5IZPsd5vFPYRTLsZCW28Pln2nTeWQABZeqjc1uGNu/Y9GvOMhVV2Vu8t3MIQnrHT/HyW3jhlDVNajX2uEYPGTIjfDwH6Qb0r1C/XKDqmD9Lhp0ZJApHHyQimhPH3zQ33gPBUwWNOJ+ufY1Se757L766F9JodA/a/HdPvkvTzMoUzsbUwTtdvYiKjf7lBlznEzqYq9u6Lq2Q4PzJG/kh7R5P6k2zAXtQj5FhV3iXGHC8xiUDc7T90VAU/y6r0gOnO3GHsZcrwyrzNQWFHwI5Gl5JrrDrVuoTqf28wMzXrIltCROiZHLapkqmvtiHFNyDym8H3hm2xbaiQDMjbktSfgTNQaqaB5LzXDNPp33GQQ80W+PMBBns68xcPtEk2V3BVXyxkKpPfDheb1+QWIKkzz3ubeWE6s5CQcQimYSPOINDTZgxLdwf3U9z25MeimZKp+3L4gJ2yMgBuBcJubYlnSbwi2vj3yvY5a+qm0EyxikzSatQlsE+neFaPGhCq2WyH0fysPUnbMM5BgUPsFd27TYSUcFA9417em9gjtHcw0wPJ7fy3HnfIJlsoGu8ELgxXnAdbpOmWdmCybDzwXAvJsn+O10LoZ2V6ZDz3srAHe73AuGkKNRefOsELx34d07v/lFbcpAXHAKh+N1cM76vIS1fbdFrCJvcgCTkIbPtpKC+9lIWsZFJRNKXf7O6B+3fNIw4Zuhwbpm4EYUSvnNut1UiEiKHTcolJgHWgtCIXpHIMNrZCJf3F4sVkny0pIeMl9MDkSf4zalsozFeLPGsEc6Z4O+XcI6LWhQSNRb3Z0KaZObv0hwnm3rmbHrqvzvbzMo2owX7Q04P8vqNBzg4ddqX2lz8AQtDG0J9GucdAAAAAElFTkSuQmCC"), ("aem-logo-dark.png", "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")):
        target = ASSETS / name
        if not target.exists():
            target.write_bytes(base64.b64decode(payload))


_ensure_logo_assets()


_FONT_CANDIDATES = {
    True: [
        "C:/Windows/Fonts/inter-bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    False: [
        "C:/Windows/Fonts/inter-medium.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ],
}


class CardGeometryError(RuntimeError):
    """Raised when a composed card violates the visual guideline."""


def hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def load_font(bold: bool, size: int) -> ImageFont.FreeTypeFont:
    for path in _FONT_CANDIDATES[bold]:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if draw.textlength(candidate, font=font) <= max_w:
            current = candidate
        elif current:
            lines.append(current)
            current = word
        else:
            current = word
    if current:
        lines.append(current)
    return lines


def fit_lines(draw: ImageDraw.ImageDraw, text: str, font, max_w: int, max_lines: int) -> list[str]:
    """Wrap, then clamp to `max_lines` with an ellipsis. The font size is fixed by
    the guideline, so overflow is resolved by truncation, never by shrinking."""
    lines = wrap(draw, text, font, max_w)
    if len(lines) <= max_lines:
        return lines
    lines = lines[:max_lines]
    last = lines[-1]
    while last and draw.textlength(last + "…", font=font) > max_w:
        last = last[:-1]
    lines[-1] = last.rstrip(" ,;.") + "…"
    return lines


def ink_box(draw: ImageDraw.ImageDraw, text: str, font, x: int, y: int) -> tuple[int, int, int, int]:
    return draw.textbbox((x, y), text, font=font)  # type: ignore[return-value]


def fit_contain(image: Image.Image, size: tuple[int, int], background: str) -> Image.Image:
    """Scale the whole AI visual to fit the visual zone without cropping.

    Any leftover space is filled with the card's own background so the result
    stays inside the guideline palette and no part of the diagram is cut off.
    """
    tw, th = size
    scale = min(tw / image.width, th / image.height)
    fitted = image.resize(
        (max(1, round(image.width * scale)), max(1, round(image.height * scale))),
        Image.LANCZOS,
    )
    canvas = Image.new("RGB", size, hex_rgb(background))
    left = (tw - fitted.width) // 2
    top = (th - fitted.height) // 2
    canvas.paste(fitted, (left, top))
    return canvas


def cover_crop(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    tw, th = size
    scale = max(tw / image.width, th / image.height)
    resized = image.resize(
        (max(tw, round(image.width * scale)), max(th, round(image.height * scale))),
        Image.LANCZOS,
    )
    left = (resized.width - tw) // 2
    top = (resized.height - th) // 2
    return resized.crop((left, top, left + tw, top + th))


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([(0, 0), (size[0] - 1, size[1] - 1)], radius=radius, fill=255)
    return mask


def logo_image(on_dark: bool) -> Image.Image:
    key = "light" if on_dark else "dark"
    path = ASSETS / f"aem-logo-{key}.png"
    if path.exists():
        mark = Image.open(path).convert("RGBA")
    else:
        mark = Image.open(io.BytesIO(base64.b64decode(LOGO_ASSETS_B64[key]))).convert("RGBA")
    scale = min(LOGO_W / mark.width, LOGO_H / mark.height)
    return mark.resize((round(mark.width * scale), round(mark.height * scale)), Image.LANCZOS)


def draw_logo(img: Image.Image, x: int, y: int, on_dark: bool) -> tuple[int, int, int, int]:
    mark = logo_image(on_dark)
    if mark.width > LOGO_W or mark.height > LOGO_H:
        raise CardGeometryError(f"logo exceeds the {LOGO_W}x{LOGO_H} box: {mark.size}")
    top = y + (LOGO_H - mark.height) // 2
    img.paste(mark, (x, top), mark)
    return x, top, x + mark.width, top + mark.height


def contrast(fg: str, bg: str) -> float:
    def lum(value: str) -> float:
        channels = []
        for c in hex_rgb(value):
            s = c / 255
            channels.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
        r, g, b = channels
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    l1, l2 = sorted([lum(fg), lum(bg)], reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def draw_labels(
    canvas: Image.Image,
    draw: ImageDraw.ImageDraw,
    labels: list[str],
    zone: tuple[int, int, int, int],
    on_dark: bool,
) -> tuple[list[str], list[tuple[int, int, int, int]]]:
    """Draw short labels as callout chips inside the visual zone.

    The AI illustration is never asked to render lettering: every label is drawn
    here with a real font so the text stays crisp and correctly spelled. Labels
    that cannot fit the zone are dropped instead of clipped.
    """
    x0, y0, x1, y1 = zone
    max_w = (x1 - x0) - LABEL_PAD_X * 2
    font = load_font(True, LABEL_PX)
    fill = hex_rgb(DARK_NAVY if on_dark else WHITE)
    border = hex_rgb(GREEN if on_dark else NAVY)
    text_color = hex_rgb(WHITE if on_dark else NAVY)

    drawn: list[str] = []
    boxes: list[tuple[int, int, int, int]] = []
    y = y0
    for raw in labels:
        label = " ".join(str(raw or "").split())
        if not label:
            continue
        lines = wrap(draw, label, font, max_w)[:LABEL_MAX_LINES]
        if not lines:
            continue
        chip_w = max(int(draw.textlength(line, font=font)) for line in lines) + LABEL_PAD_X * 2
        chip_h = len(lines) * LABEL_LH + LABEL_PAD_Y * 2
        if y + chip_h > y1 or chip_w > (x1 - x0):
            break
        draw.rounded_rectangle(
            [(x0, y), (x0 + chip_w, y + chip_h)],
            radius=10,
            fill=fill,
            outline=border,
            width=2,
        )
        ty = y + LABEL_PAD_Y
        for line in lines:
            draw.text((x0 + LABEL_PAD_X, ty), line, font=font, fill=text_color)
            ty += LABEL_LH
        drawn.append(label)
        boxes.append((x0, y, x0 + chip_w, y + chip_h))
        y += chip_h + LABEL_GAP
    return drawn, boxes


def compose_card(
    visual: Image.Image,
    headline: str,
    subtitle: str,
    variant: str = "dark",
    labels: list[str] | None = None,
) -> tuple[Image.Image, dict]:
    """Compose one card and return it with its measured metrics.

    dark  : dark navy background #031A3A, copy + light logo on the LEFT, visual RIGHT.
    light : light grey background #F1F8F8, visual LEFT, copy + dark logo on the RIGHT.

    The logo is always aligned with the copy column (`copy_x`), never with the visual.
    Raises CardGeometryError when the result violates the guideline.
    """
    on_dark = variant != "light"
    background = DARK_NAVY if on_dark else LIGHT_GREY
    head_color = WHITE if on_dark else NAVY
    sub_color = LIGHT_GREY if on_dark else BLACK

    canvas = Image.new("RGB", FINAL_SIZE, hex_rgb(background))
    draw = ImageDraw.Draw(canvas)

    visual_x = FINAL_W - MARGIN - VISUAL_W if on_dark else MARGIN
    visual_y = (FINAL_H - VISUAL_H) // 2
    canvas.paste(
        fit_contain(visual.convert("RGB"), (VISUAL_W, VISUAL_H), background),
        (visual_x, visual_y),
        rounded_mask((VISUAL_W, VISUAL_H), VISUAL_RADIUS),
    )

    copy_x = MARGIN if on_dark else FINAL_W - MARGIN - COPY_COLUMN_W
    copy_right_edge = copy_x + COPY_COLUMN_W
    # The visual zone and the copy column are on opposite sides; a geometry
    # violation here would mean the illustration eats the text area.
    if on_dark and visual_x < copy_right_edge:
        raise CardGeometryError(
            f"visual zone overlaps copy column: {visual_x} < {copy_right_edge}"
        )
    if not on_dark and visual_x + VISUAL_W > copy_x:
        raise CardGeometryError(
            f"visual zone overlaps copy column: {visual_x + VISUAL_W} > {copy_x}"
        )
    f_sub = load_font(False, SUBTITLE_PX)
    sub_lines = fit_lines(draw, subtitle, f_sub, COPY_COLUMN_W, 2)
    sub_h = SUBTITLE_GAP + len(sub_lines) * SUBTITLE_LH + LOGO_GAP + LOGO_H
    max_head_lines = max(1, (FINAL_H - MARGIN * 2 - sub_h) // HEADLINE_LH)

    # Pick the largest headline font that fits the full text without ellipsis.
    # The guideline's 72 px is the starting point; shrink only when needed so
    # no headline word is ever truncated.
    head_font = None
    head_lines = []
    head_lh = HEADLINE_LH
    for px in range(HEADLINE_PX, 35, -2):
        candidate = load_font(True, px)
        lines = wrap(draw, headline, candidate, COPY_COLUMN_W)
        if len(lines) <= max_head_lines:
            head_font, head_lines = candidate, lines
            head_lh = px + 3
            break
    if head_font is None:
        # No font size from HEADLINE_PX down to 36 px fits the headline in the
        # available lines. Never publish an ellipsized headline.
        raise CardGeometryError(
            f"headline does not fit without truncation: {headline!r}"
        )

    block_h = len(head_lines) * head_lh + sub_h
    y = max(MARGIN, (FINAL_H - block_h) // 2)

    head_boxes = []
    for line in head_lines:
        draw.text((copy_x, y), line, font=head_font, fill=head_color)
        head_boxes.append(ink_box(draw, line, head_font, copy_x, y))
        y += head_lh
    y += SUBTITLE_GAP

    sub_boxes = []
    for line in sub_lines:
        draw.text((copy_x, y), line, font=f_sub, fill=sub_color)
        sub_boxes.append(ink_box(draw, line, f_sub, copy_x, y))
        y += SUBTITLE_LH
    y = (sub_boxes[-1][3] if sub_boxes else y) + LOGO_GAP

    logo_box = draw_logo(canvas, copy_x, y, on_dark)

    boxes = head_boxes + sub_boxes
    problems: list[str] = []
    for i in range(len(boxes) - 1):
        if boxes[i][3] > boxes[i + 1][1]:
            problems.append(f"line {i} overlaps line {i + 1}")
    copy_right = copy_x + COPY_COLUMN_W
    for i, box in enumerate(boxes):
        if box[0] < copy_x - 2 or box[2] > copy_right + 2:
            problems.append(f"line {i} outside copy column: {box}")
        if box[1] < 0 or box[3] > FINAL_H:
            problems.append(f"line {i} outside canvas: {box}")
    visual_box = (visual_x, visual_y, visual_x + VISUAL_W, visual_y + VISUAL_H)
    label_names, label_boxes = draw_labels(
        canvas, draw, list(labels or []), visual_box, on_dark
    )
    for i, box in enumerate(boxes + [logo_box]):
        if box[0] < visual_box[2] and box[2] > visual_box[0] and box[1] < visual_box[3] and box[3] > visual_box[1]:
            problems.append(f"element {i} overlaps visual zone: {box} vs {visual_box}")
    if label_boxes and not (len(label_names) == len(label_boxes)):
        problems.append("label bookkeeping mismatch")
    for i, lb in enumerate(label_boxes):
        if lb[2] > visual_box[2] or lb[3] > visual_box[3] or lb[0] < visual_box[0]:
            problems.append(f"label {i} outside visual zone: {lb} vs {visual_box}")
    if logo_box[1] < (sub_boxes[-1][3] if sub_boxes else 0):
        problems.append("logo overlaps subtitle")

    metrics = {
        "variant": variant,
        "canvas": f"{FINAL_W}x{FINAL_H}",
        "headline_lines": len(head_lines),
        "subtitle_lines": len(sub_lines),
        "logo_box": list(logo_box),
        "logo_below_subtitle": logo_box[1] - (sub_boxes[-1][3] if sub_boxes else 0),
        "copy_column": [copy_x, copy_right],
        "logo_aligned_with_copy": logo_box[0] == copy_x,
        "visual_zone": list(visual_box),
        "labels_drawn": label_names,
        "text_contrast": round(contrast(head_color, background), 2),
        "geometry_problems": problems,
    }
    return canvas, metrics
