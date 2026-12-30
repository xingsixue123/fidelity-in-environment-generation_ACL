`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n
);
    initial begin

        rst_n <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (37) @(posedge clk);
        #2 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (21) @(posedge clk);
        #2 rst_n = 1'b0;
        @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (20) @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_Q;
        int errortime_Q;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic [3:0] Q_ref;
    logic [3:0] Q_dut;

    wire match_Q = (Q_ref === (Q_ref ^ Q_dut ^ Q_ref));
    wire tb_match = match_Q;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n );

    RefModule good1 (
        .clk,
        .rst_n,
        .Q(Q_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .Q(Q_dut) );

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
        if (!match_Q) begin
            if (stats1.errors_Q == 0) stats1.errortime_Q = $time;
            stats1.errors_Q = stats1.errors_Q + 1'b1;
        end
    end

    final begin
        if (stats1.errors_Q) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Q", stats1.errors_Q, stats1.errortime_Q);
        else $display("Hint: Output '%s' has no mismatches.", "Q");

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
