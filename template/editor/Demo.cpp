// The module's demo: what it does, on its real functions and without a game. The editor shows it on the module's page in [Modules]
// (engine docs/MODULES.md "Demos").
#include "mymodule/sim/Counter.h"
#include "mymodule/view/CounterView.h"

#include "mealkit/editor/ModuleDemo.h"

MEALKIT_MODULE_DEMO(mymodule_demo, "mymodule", "Count to the limit") {
    static mealkit::editor::ModuleDemo demo = mealkit::editor::ModuleDemo::atGameRate();
    static mymodule::Counter counter;

    const mealkit::u32 steps = demo.begin(window, "Counts up to a limit and says when it got there.");
    if (demo.restarted()) counter = {};
    for (mealkit::u32 i = 0; i < steps; ++i) demo.nextTick(); // the module's own step goes here

    demo.section("Counter");
    char text[32];
    std::snprintf(text, sizeof(text), "%u of %u", counter.value, counter.limit);
    demo.bar(mymodule::fill(counter), text);
    if (demo.button("Add one") && mymodule::add(counter)) demo.event("the limit was reached");

    demo.lookFor({{"Go past the limit", "Nothing more is added, and it is reported once."}});
    demo.events();
    demo.code("MEALKIT_FIELD(mymodule::Counter, counter, {}, \"Counter\");   // in your Pawn or WorldState\n"
              "\n"
              "if (mymodule::add(pawn.counter)) { /* the limit was reached this tick */ }");
}
