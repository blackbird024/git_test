# trading-guard · bloqueo del bróker fuera de horario (Ubuntu)

Fuera de tu horario, los servidores de Tradovate quedan bloqueados en `/etc/hosts`: TradingView sigue funcionando
para analizar y para Replay, pero no puede conectar con el bróker, así que no puedes poner órdenes.

- **Horario permitido:** lunes a viernes, **9:00-11:00 Italia** (mañana, sesión de Londres) y 9:00-11:30 Nueva York = **15:00-17:30 Italia**
  (las semanas en que Europa y EE. UU. cambian de hora en fechas distintas se ajustan solas: 14:00-16:30 Italia).
- **Al empezar el bloqueo** se cierra TradingView una vez, para cortar la conexión que estuviera abierta.
- **Tus stops y objetivos ya enviados siguen funcionando**: viven en el servidor del bróker.

## Lucid Trading
La web de Lucid está bloqueada siempre, a cualquier hora. Solo se abre 24 h al registrar un retiro ya cobrado
(`sudo trading-guard retiro`), y luego se vuelve a bloquear sola.

## Instalar
```bash
cd ~/Descargas        # o donde guardaste trading-guard e instalar.sh
chmod +x trading-guard instalar.sh
sudo ./instalar.sh
```

## Usar
```bash
trading-guard status              # ¿dentro o fuera de horario? ¿cuántas emergencias este mes?
sudo trading-guard emergencia     # 15 minutos SOLO para cerrar una posición; queda registrado
sudo trading-guard retiro         # tras cobrar un retiro: abre Lucid Trading 24 h; queda registrado con el importe
```

## Comprobar que bloquea
Fuera de horario, intenta conectar Tradovate en TradingView: no debería poder. Si conecta, el bróker usa otro
servidor: mira `sudo ss -tnp | grep -i tradingview` o avisa para añadirlo a `HOSTS_BLOQUEADOS`.

## Cambiar el horario o desinstalar
Edita `INICIO`, `FIN` y `DIAS` al principio de `/usr/local/sbin/trading-guard` (hora de Nueva York).
Desinstalar: `sudo ./instalar.sh --quitar` (deja `/etc/hosts` limpio; hay copia en `/etc/hosts.antes-de-trading-guard`).

> Es un freno, no una cárcel: con `sudo` siempre puedes quitarlo. Su valor es que saltártelo exige un acto
> consciente, y cada emergencia queda apuntada en `/var/log/trading-guard.log`.
