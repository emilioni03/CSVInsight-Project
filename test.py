# ingresar producto, vender productos y inventario que tenemos 

# ingreso de productos

productos = {}
tienda_abierta = True

def venta_productos():
    print("\n" + "=" * 20)
    print("Venta de Productos")
    nombre_producto = str(input("Ingresa el nombre del producto que deseas vender: ")).lower()
    if nombre_producto in productos:
        cantidad_vendida = int(input("Ingresa la cantidad que deseas vender: "))
        if cantidad_vendida <= productos[nombre_producto]["cantidad"]:
            productos[nombre_producto]["cantidad"] -= cantidad_vendida
            print(f"Producto vendido: {nombre_producto}, Cantidad: {cantidad_vendida}")
            total_venta = productos[nombre_producto]["precio"] * cantidad_vendida
            print(f"Total de la venta: ${total_venta}")
        else:
            print("No hay suficiente inventario.")
    else:
        print("Producto no encontrado.")


while tienda_abierta:
    nombre_producto = str(input("Ingresa el nombre del producto (o 'salir' para terminar): ")).lower()
    if nombre_producto == "salir":
        break
    precio_producto = float(input("Ingresa el precio del producto: "))
    cantidad_producto = int(input("Ingresa la cantidad del producto: "))
    productos[nombre_producto] = {"precio": precio_producto, "cantidad": cantidad_producto}

    print("\n" + "=" * 20)
    print("Inventario actual:")
    for producto, info in productos.items():
        print(f"- {producto}: ${info['precio']} (Cantidad: {info['cantidad']})")

    agregar_productos = input("Deseas agregar otro producto? (si/no): ")
    if agregar_productos.lower() == "no":
        venta_productos()
        respuesta = str(input("Deseas vender un producto? (si/no): "))
        if respuesta.lower() == "si":
            aun_vendiendo = True
            while aun_vendiendo:
                venta_productos()   

cerrar_tienda = input("Deseas cerrar la tienda? (si/no): ")
if cerrar_tienda.lower() == "si":
    tienda_abierta = False
    print("\n" + "=" * 20)
    print("Total Ventas:")
    for producto, info in productos.items():
        print(f"- {producto}: ${info['precio']} (Cantidad restante: {info['cantidad']})")
    print("La tienda ha sido cerrada.")
