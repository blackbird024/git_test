//+------------------------------------------------------------------+
//| ZonaRuidoNY.mq5 · Expert Advisor para MT5 (solo cuentas DEMO por defecto)
//| Zona de ruido NY ("Beat the Market", Zarattini, Aziz y Barbon 2024) con las reglas del laboratorio
//| (laboratorio/run_ruido_objetivo.py): stop 50 pts, objetivo 100 pts (1:2), 2 MNQ → 200 $ de riesgo,
//| mitad de tamaño si el saldo cae 1.000 $ desde su máximo.
//|
//| Reglas:
//|  1. Ruido de cada vela de 5 min = media de |cierre / apertura 9:30 − 1| a esa hora en los 14 últimos días completos.
//|  2. Banda sup. = max(apertura 9:30, cierre de ayer) × (1 + ruido); inf. = min(...) × (1 − ruido).
//|  3. Al cierre de cada media hora (10:00 … 15:30 NY): largo y cierre < max(banda sup., media del día) → cierra;
//|     corto y cierre > min(banda inf., media) → cierra. Sin posición: cierre > banda sup. → compra; < banda inf. → vende.
//|  4. Stop 50 pts y objetivo 100 pts desde la entrada. 5. Cierre de todo a las 15:55 NY.
//| "Media del día" = media de (máx+mín+cierre)/3 de las velas de 5 min de la sesión.
//| Úsalo en el CFD del Nasdaq 100 de tu bróker (NAS100 / US100 / USTEC) o en el futuro si lo ofrece.
//+------------------------------------------------------------------+
#property copyright "Laboratorio de Martino"
#property version   "1.00"
#property description "Zona de ruido NY · stop 50 · objetivo 100 · por defecto SOLO en cuentas demo"
#include <Trade/Trade.mqh>

input int    InpLookback  = 14;      // Días para medir el ruido
input double InpStopPts   = 50;      // Stop (puntos del índice)
input double InpTargetPts = 100;     // Objetivo (puntos; 0 = sin objetivo)
input bool   InpUsarMedia = true;    // Salir también si cruza la media del día
input double InpRiesgoUSD = 200;     // Riesgo por operación en la divisa de la cuenta (2 MNQ × 50 pts × 2 $)
input double InpBajaSiCae = 1000;    // Si el saldo cae esto desde su máximo → mitad de riesgo (0 = nunca)
input int    InpOffsetNY  = 7;       // Hora del servidor − hora de Nueva York (casi todos los brókers MT5: 7)
input string InpSinOperar = "2026.12.24,2027.11.26"; // Medias jornadas: no se opera (YYYY.MM.DD separadas por comas)
input long   InpMagic     = 260523;  // Número mágico
input bool   InpSoloDemo  = true;    // Bloquear en cuentas reales

CTrade trade;
double   g_sigma[78];
bool     g_ok = false;
double   g_open = 0, g_pc = 0;
long     g_day = -1;
datetime g_lastBar = 0;
string   g_gvPeak;

long NyDay(datetime srv)   { return (long)((srv - InpOffsetNY * 3600) / 86400); }
int  NyMin(datetime srv)   { MqlDateTime t; TimeToStruct(srv - InpOffsetNY * 3600, t); return t.hour * 60 + t.min; }
int  NyDow(datetime srv)   { MqlDateTime t; TimeToStruct(srv - InpOffsetNY * 3600, t); return t.day_of_week; }

bool DiaSinOperar(datetime srv)
{
   string hoy = TimeToString(srv - InpOffsetNY * 3600, TIME_DATE);
   return StringFind(InpSinOperar, hoy) >= 0;
}

//--- Construye el perfil de ruido, la apertura de hoy y el cierre de ayer con velas de 5 min
bool Preparar(long hoy)
{
   MqlRates r[];
   ArraySetAsSeries(r, false);
   int n = CopyRates(_Symbol, PERIOD_M5, 0, 12000, r);
   if(n < 2000) { Print("Pocas velas de 5 min en el historial: ", n); return false; }
   double sum[78]; ArrayInitialize(sum, 0);
   int used = 0;
   double tmp[78]; int cnt = 0; long cur = -1; double op = 0; double lastClose = 0; bool haveToday = false;
   // recorrido de los días de atrás hacia delante, guardando los perfiles completos en una lista
   double prof[]; ArrayResize(prof, 0);
   for(int i = 0; i < n; i++)
   {
      long d = NyDay(r[i].time);
      int  m = NyMin(r[i].time);
      if(m < 570 || m > 955) continue;
      int k = (m - 570) / 5;
      if(d != cur)
      {
         if(cur >= 0 && cur < hoy && cnt == 78)
         {
            int s = ArraySize(prof); ArrayResize(prof, s + 78);
            for(int j = 0; j < 78; j++) prof[s + j] = tmp[j];
         }
         cur = d; cnt = 0; op = r[i].open; ArrayInitialize(tmp, -1);
      }
      if(d == hoy)
      {
         if(k == 0) { g_open = r[i].open; haveToday = true; }
         continue;
      }
      if(tmp[k] < 0) { tmp[k] = MathAbs(r[i].close / op - 1.0); cnt++; }
      lastClose = r[i].close;                      // último cierre de sesión antes de hoy
   }
   int ndays = ArraySize(prof) / 78;
   if(ndays < InpLookback || !haveToday) return false;
   ArrayInitialize(g_sigma, 0);
   for(int dd = ndays - InpLookback; dd < ndays; dd++)
      for(int j = 0; j < 78; j++) g_sigma[j] += prof[dd * 78 + j] / InpLookback;
   g_pc = lastClose;
   return true;
}

//--- Media de (máx+mín+cierre)/3 de las velas de hoy hasta la última cerrada
double MediaHoy(long hoy)
{
   MqlRates r[]; ArraySetAsSeries(r, true);
   int n = CopyRates(_Symbol, PERIOD_M5, 1, 100, r);
   double s = 0; int c = 0;
   for(int i = 0; i < n; i++)
   {
      if(NyDay(r[i].time) != hoy) break;
      int m = NyMin(r[i].time);
      if(m < 570 || m > 955) continue;
      s += (r[i].high + r[i].low + r[i].close) / 3.0; c++;
   }
   return c > 0 ? s / c : 0;
}

int Posicion()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(PositionSelectByTicket(t) && PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagic)
         return PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
   }
   return 0;
}

void Cerrar(string why)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(PositionSelectByTicket(t) && PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagic)
      {
         trade.PositionClose(t);
         Print("SALIDA (", why, ") ticket ", t);
      }
   }
}

double Lotes()
{
   double bal  = AccountInfoDouble(ACCOUNT_BALANCE);
   double peak = GlobalVariableCheck(g_gvPeak) ? GlobalVariableGet(g_gvPeak) : bal;
   if(bal > peak) { peak = bal; GlobalVariableSet(g_gvPeak, peak); }
   double riesgo = InpRiesgoUSD;
   if(InpBajaSiCae > 0 && peak - bal >= InpBajaSiCae) riesgo /= 2.0;
   double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tv <= 0 || ts <= 0) return 0;
   double porPuntoYLote = tv / ts;
   double lots = riesgo / (InpStopPts * porPuntoYLote);
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN), vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   lots = MathFloor(lots / step) * step;
   if(lots < vmin) { Print("Riesgo demasiado pequeño para el lote mínimo de ", _Symbol); return 0; }
   return MathMin(lots, vmax);
}

void Abrir(int lado)
{
   double lots = Lotes();
   if(lots <= 0) return;
   double px = lado == 1 ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID);
   int dg = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   double sl = NormalizeDouble(px - lado * InpStopPts, dg);
   double tp = InpTargetPts > 0 ? NormalizeDouble(px + lado * InpTargetPts, dg) : 0;
   bool ok = lado == 1 ? trade.Buy(lots, _Symbol, 0, sl, tp, "Ruido NY") : trade.Sell(lots, _Symbol, 0, sl, tp, "Ruido NY");
   Print(lado == 1 ? "COMPRA " : "VENTA ", DoubleToString(lots, 2), " lotes · SL ", sl, " · TP ", tp, ok ? "" : " · ERROR " + (string)trade.ResultRetcode());
}

int OnInit()
{
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetTypeFillingBySymbol(_Symbol);
   g_gvPeak = "RuidoNY_pico_" + (string)InpMagic;
   if(InpSoloDemo && AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO)
      Print("AVISO: la cuenta no es demo y InpSoloDemo = true → el EA no operará.");
   return INIT_SUCCEEDED;
}

void OnTick()
{
   if(InpSoloDemo && AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO) return;
   datetime bar = iTime(_Symbol, PERIOD_M5, 0);
   if(bar == g_lastBar) return;
   g_lastBar = bar;
   long hoy = NyDay(bar);
   int  mEnd = NyMin(bar);                       // la vela que acaba de cerrar terminó en este minuto (hora NY)
   int  dow = NyDow(bar);
   if(dow == 0 || dow == 6) return;

   // seguridad: nada abierto fuera de la sesión
   if((mEnd > 960 || mEnd < 570) && Posicion() != 0) Cerrar("fuera de sesión");
   if(mEnd == 955 && Posicion() != 0) { Cerrar("15:55 NY"); return; }
   if(mEnd < 600 || mEnd > 930 || (mEnd - 570) % 30 != 0) return;
   if(DiaSinOperar(bar)) return;

   if(g_day != hoy) { g_ok = Preparar(hoy); if(g_ok) g_day = hoy; }
   if(!g_ok) { Print("Sin perfil de ruido todavía (historial o apertura de hoy)"); return; }

   int k = (mEnd - 570) / 5 - 1;                 // índice de la vela que acaba de cerrar
   double cl = iClose(_Symbol, PERIOD_M5, 1);
   double ub = MathMax(g_open, g_pc) * (1 + g_sigma[k]);
   double lb = MathMin(g_open, g_pc) * (1 - g_sigma[k]);
   double med = MediaHoy(hoy);
   int pos = Posicion();
   bool sale = (pos == 1 && cl < (InpUsarMedia ? MathMax(ub, med) : ub)) || (pos == -1 && cl > (InpUsarMedia ? MathMin(lb, med) : lb));
   if(sale) { Cerrar("vuelve a la zona"); pos = 0; }
   if(pos == 0 && cl > ub) Abrir(1);
   else if(pos == 0 && cl < lb) Abrir(-1);
   Comment(StringFormat("Zona de ruido NY · %02d:%02d NY\nBanda %.2f – %.2f · media %.2f · cierre %.2f\nPosición %s",
                        mEnd / 60, mEnd % 60, lb, ub, med, cl, Posicion() == 1 ? "LARGO" : Posicion() == -1 ? "CORTO" : "fuera"));
}
//+------------------------------------------------------------------+
