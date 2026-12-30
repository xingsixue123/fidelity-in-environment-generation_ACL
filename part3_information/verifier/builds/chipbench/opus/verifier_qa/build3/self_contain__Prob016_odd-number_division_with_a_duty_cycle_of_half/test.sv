`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst
);
    initial begin

        rst <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst = 1'b1;
        repeat (100) @(posedge clk);
        #2 rst = 1'b0;             // reset while high
        repeat (2) @(posedge clk);
        @(negedge clk);
        #2 rst = 1'b1;             // release in the low phase of clk_in
        repeat (60) @(posedge clk);
        @(negedge clk);
        #3 rst = 1'b0;
        @(posedge clk);
        #3 rst = 1'b1;
        repeat (30) @(posedge clk);
        @(negedge clk);
        #2 rst = 1'b0;
        @(posedge clk);
        @(negedge clk);
        #2 rst = 1'b1;
        repeat (80) @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_clk_out7;
        int errortime_clk_out7;

        int clocks;
    } stats;

    stats stats1;

    reg clk_in=0;
    initial forever
        #5 clk_in = ~clk_in;

    logic rst;
    logic clk_out7_ref;
    logic clk_out7_dut;

    wire match_clk_out7 = (clk_out7_ref === (clk_out7_ref ^ clk_out7_dut ^ clk_out7_ref));
    wire tb_match = match_clk_out7;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk_in),
        .rst );

    RefModule good1 (
        .clk_in,
        .rst,
        .clk_out7(clk_out7_ref) );

    TopModule top_module1 (
        .clk_in,
        .rst,
        .clk_out7(clk_out7_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk_in.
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
        if (!match_clk_out7) begin
            if (stats1.errors_clk_out7 == 0) stats1.errortime_clk_out7 = $time;
            stats1.errors_clk_out7 = stats1.errors_clk_out7 + 1'b1;
        end
    end

    final begin
        if (stats1.errors_clk_out7) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out7", stats1.errors_clk_out7, stats1.errortime_clk_out7);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out7");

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
