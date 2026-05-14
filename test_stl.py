import marimo

__generated_with = "0.23.6"
app = marimo.App()


@app.cell
def _():

    import rtamt

    spec = rtamt.StlDiscreteTimeSpecification()
    spec.declare_var("x", "float")
    spec.spec = "always[0,10](x >= 3)"
    spec.parse()

    root = spec.ast.specs[0]

    print(type(root))
    print(root.name)
    print(root.children)
    return


if __name__ == "__main__":
    app.run()
