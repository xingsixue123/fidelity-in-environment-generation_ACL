`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_mux_out = 0;
    int errortime_mux_out = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [1:0] d0;
    logic [1:0] d1;
    logic [1:0] d2;
    logic [1:0] d3;
    logic [1:0] sel;
    logic [1:0] mux_out_ref;
    logic [1:0] mux_out_dut;

    RefModule good1 (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_ref) );

    TopModule top_module1 (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_dut) );

    wire tb_match = (mux_out_ref === (mux_out_ref ^ mux_out_dut ^ mux_out_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(mux_out_ref === (mux_out_ref ^ mux_out_dut ^ mux_out_ref))) begin
            if (errors_mux_out == 0) errortime_mux_out = $time;
            errors_mux_out++;
        end
    end

    initial begin
        d0 <= 2'b11; d1 <= 2'b10; d2 <= 2'b01; d3 <= 2'b00; sel <= 2'b00;
        // the example values
        for (int i = 0; i < 4; i++) @(posedge clk) sel <= i[1:0];
        // all 1024 input combinations
        for (int i = 0; i < 1024; i++) @(posedge clk) {d0, d1, d2, d3, sel} <= i[9:0];
        repeat (500) @(posedge clk) {d0, d1, d2, d3, sel} <= 10'($urandom);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_mux_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mux_out", errors_mux_out, errortime_mux_out);
        else $display("Hint: Output '%s' has no mismatches.", "mux_out");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
