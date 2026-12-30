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
        repeat (87 * 5 + 11) @(posedge clk);
        #2 rst = 1'b0;
        repeat (3) @(posedge clk);
        #2 rst = 1'b1;
        repeat (87 * 3 + 40) @(posedge clk);
        #2 rst = 1'b0;
        @(posedge clk);
        @(negedge clk);
        #2 rst = 1'b1;
        repeat (200) @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_clk_out;
        int errortime_clk_out;

        int clocks;
    } stats;

    stats stats1;

    reg clk_in=0;
    initial forever
        #5 clk_in = ~clk_in;

    logic rst;
    logic clk_out_ref;
    logic clk_out_dut;

    wire match_clk_out = (clk_out_ref === (clk_out_ref ^ clk_out_dut ^ clk_out_ref));
    wire tb_match = match_clk_out;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk_in),
        .rst );

    RefModule good1 (
        .clk_in,
        .rst,
        .clk_out(clk_out_ref) );

    TopModule top_module1 (
        .clk_in,
        .rst,
        .clk_out(clk_out_dut) );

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
        if (!match_clk_out) begin
            if (stats1.errors_clk_out == 0) stats1.errortime_clk_out = $time;
            stats1.errors_clk_out = stats1.errors_clk_out + 1'b1;
        end
    end

    final begin
        if (stats1.errors_clk_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out", stats1.errors_clk_out, stats1.errortime_clk_out);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out");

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
