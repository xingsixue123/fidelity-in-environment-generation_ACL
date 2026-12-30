`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic [1:0] d0,
    output logic [1:0] d1,
    output logic [1:0] d2,
    output logic [1:0] d3,
    output logic [1:0] sel
);
    initial begin

        d0 <= 2'b11; d1 <= 2'b10; d2 <= 2'b01; d3 <= 2'b00; sel <= 2'b00;
        // the example values first
        for (int s = 0; s < 4; s++) begin @(posedge clk); sel <= s[1:0]; end
        // all 1024 combinations
        for (int i = 0; i < 1024; i++) begin
            @(posedge clk);
            {sel, d3, d2, d1, d0} <= i[9:0];
        end
        repeat (300) begin
            @(posedge clk);
            {sel, d3, d2, d1, d0} <= $urandom;
        end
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

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic [1:0] d0;
    logic [1:0] d1;
    logic [1:0] d2;
    logic [1:0] d3;
    logic [1:0] sel;
    logic [1:0] mux_out_ref;
    logic [1:0] mux_out_dut;

    wire match_mux_out = (mux_out_ref === (mux_out_ref ^ mux_out_dut ^ mux_out_ref));
    wire tb_match = match_mux_out;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .d0,
        .d1,
        .d2,
        .d3,
        .sel );

    RefModule good1 (
        .d0,
        .d1,
        .d2,
        .d3,
        .sel,
        .mux_out(mux_out_ref) );

    TopModule top_module1 (
        .d0,
        .d1,
        .d2,
        .d3,
        .sel,
        .mux_out(mux_out_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_mux_out) begin
            if (stats1.errors_mux_out == 0) stats1.errortime_mux_out = $time;
            stats1.errors_mux_out = stats1.errors_mux_out + 1'b1;
        end
    end

    final begin
        if (stats1.errors_mux_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mux_out", stats1.errors_mux_out, stats1.errortime_mux_out);
        else $display("Hint: Output '%s' has no mismatches.", "mux_out");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
