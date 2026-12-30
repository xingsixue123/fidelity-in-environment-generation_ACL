`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic [1:0] d0, d1, d2, d3,
    output logic [1:0] sel
);
    initial begin
        // Given values from the specification, sel sweeping 00 -> 11
        d0 <= 2'b11; d1 <= 2'b10; d2 <= 2'b01; d3 <= 2'b00; sel <= 2'b00;
        repeat (4) @(posedge clk) sel <= sel + 2'd1;
        // Exhaustive: every input combination (2^10)
        for (int i = 0; i < 1024; i++) begin
            @(posedge clk);
            {d0, d1, d2, d3, sel} <= i[9:0];
        end
        // Random
        repeat (300) @(posedge clk) {d0, d1, d2, d3, sel} <= $urandom;
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_mux_out;
        int errortime_mux_out;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [1:0] d0, d1, d2, d3, sel;
    logic [1:0] mux_out_ref, mux_out_dut;

    stimulus_gen stim1 (.clk, .d0, .d1, .d2, .d3, .sel);
    RefModule good1     (.d0, .d1, .d2, .d3, .sel, .mux_out(mux_out_ref));
    TopModule top_module1 (.d0, .d1, .d2, .d3, .sel, .mux_out(mux_out_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { mux_out_ref } === ( { mux_out_ref } ^ { mux_out_dut } ^ { mux_out_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (mux_out_ref !== (mux_out_ref ^ mux_out_dut ^ mux_out_ref)) begin
            if (stats1.errors_mux_out == 0) stats1.errortime_mux_out = $time;
            stats1.errors_mux_out++;
        end
        #1;
    end

    final begin
        if (stats1.errors_mux_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mux_out", stats1.errors_mux_out, stats1.errortime_mux_out);
        else $display("Hint: Output '%s' has no mismatches.", "mux_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
