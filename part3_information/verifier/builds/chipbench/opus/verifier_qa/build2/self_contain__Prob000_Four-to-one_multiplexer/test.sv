`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic [1:0] d0;
    logic [1:0] d1;
    logic [1:0] d2;
    logic [1:0] d3;
    logic [1:0] sel;
    wire [1:0] mux_out_ref;
    wire [1:0] mux_out_dut;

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

    int clocks = 0;
    int errors = 0;
    int errors_mux_out = 0;
    int errortime_mux_out = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (mux_out_ref !== (mux_out_ref ^ mux_out_dut ^ mux_out_ref)) begin
            if (errors_mux_out == 0) errortime_mux_out = $time;
            errors_mux_out++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00; sel = 2'b00;
        // the given example values
        for (int k = 0; k < 8; k++) @(posedge clk) sel <= k[1:0];
        // arbitrary data
        repeat (500) @(posedge clk) begin d0 <= $urandom; d1 <= $urandom; d2 <= $urandom; d3 <= $urandom; sel <= $urandom; end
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

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
