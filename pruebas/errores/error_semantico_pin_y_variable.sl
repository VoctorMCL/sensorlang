// Error semántico: pin no declarado y variable usada antes de ser definida
pin sensor = A1;
temperatura = leer_analogo(sensor);

encender(bomba);
mostrar(valor);
