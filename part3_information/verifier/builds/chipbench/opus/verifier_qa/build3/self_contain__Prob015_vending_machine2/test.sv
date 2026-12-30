`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst,
    output logic d1,
    output logic d2,
    output logic sel
);

    task automatic coins(input int n, input int p1, input int p2, input int psel);
        repeat (n) begin
            @(posedge clk);
            d1 <= ($urandom % 100 < p1);
            d2 <= ($urandom % 100 < p2);
            if ($urandom % 100 < psel) sel <= ~sel;
        end
    endtask
    task automatic put(input logic c1, input logic c2, input logic s);
        @(posedge clk); d1 <= c1; d2 <= c2; sel <= s;
    endtask

    initial begin

        rst <= 1'b0; d1 <= 1'b0; d2 <= 1'b0; sel <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst = 1'b1;
        // beverage 1: 0.5+0.5+0.5, 1+0.5, 1+1 (change), 0.5+1+1 (change)
        put(1,0,0); put(1,0,0); put(1,0,0); put(0,0,0); put(0,0,0);
        put(0,1,0); put(1,0,0); put(0,0,0); put(0,0,0);
        put(0,1,0); put(0,1,0); put(0,0,0); put(0,0,0);
        put(1,0,0); put(0,1,0); put(0,1,0); put(0,0,0); put(0,0,0);
        // beverage 2: 1+1+0.5, 1+1+1 (change), coins during the dispense cycle are lost
        put(0,1,1); put(0,1,1); put(1,0,1); put(0,1,1); put(0,0,1); put(0,0,1);
        put(0,1,1); put(0,1,1); put(0,1,1); put(0,0,1); put(0,0,1);
        put(1,1,1); put(1,1,1); put(1,1,1); put(1,1,1); put(1,1,1); put(0,0,1); put(0,0,1);
        // sel switches with money inserted
        put(0,1,1); put(0,1,1); put(0,0,1); put(0,0,0); put(0,0,0);
        put(0,1,1); put(1,0,1); put(0,0,0); put(0,0,1); put(0,0,1);
        coins(300, 30, 30, 5);
        coins(200, 60, 40, 20);
        coins(200, 10, 70, 2);
        coins(2, 0, 100, 0);
        #2 rst = 1'b0;            // asynchronous reset with money inserted
        coins(3, 50, 50, 50);
        #2 rst = 1'b1;
        coins(200, 40, 40, 10);
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_out1;
        int errortime_out1;
        int errors_out2;
        int errortime_out2;
        int errors_out3;
        int errortime_out3;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst;
    logic d1;
    logic d2;
    logic sel;
    logic out1_ref;
    logic out1_dut;
    logic out2_ref;
    logic out2_dut;
    logic out3_ref;
    logic out3_dut;

    wire match_out1 = (out1_ref === (out1_ref ^ out1_dut ^ out1_ref));
    wire match_out2 = (out2_ref === (out2_ref ^ out2_dut ^ out2_ref));
    wire match_out3 = (out3_ref === (out3_ref ^ out3_dut ^ out3_ref));
    wire tb_match = match_out1 & match_out2 & match_out3;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst,
        .d1,
        .d2,
        .sel );

    RefModule good1 (
        .clk,
        .rst,
        .d1,
        .d2,
        .sel,
        .out1(out1_ref),
        .out2(out2_ref),
        .out3(out3_ref) );

    TopModule top_module1 (
        .clk,
        .rst,
        .d1,
        .d2,
        .sel,
        .out1(out1_dut),
        .out2(out2_dut),
        .out3(out3_dut) );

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
        if (!match_out1) begin
            if (stats1.errors_out1 == 0) stats1.errortime_out1 = $time;
            stats1.errors_out1 = stats1.errors_out1 + 1'b1;
        end
        if (!match_out2) begin
            if (stats1.errors_out2 == 0) stats1.errortime_out2 = $time;
            stats1.errors_out2 = stats1.errors_out2 + 1'b1;
        end
        if (!match_out3) begin
            if (stats1.errors_out3 == 0) stats1.errortime_out3 = $time;
            stats1.errors_out3 = stats1.errors_out3 + 1'b1;
        end
    end

    final begin
        if (stats1.errors_out1) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out1", stats1.errors_out1, stats1.errortime_out1);
        else $display("Hint: Output '%s' has no mismatches.", "out1");
        if (stats1.errors_out2) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out2", stats1.errors_out2, stats1.errortime_out2);
        else $display("Hint: Output '%s' has no mismatches.", "out2");
        if (stats1.errors_out3) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out3", stats1.errors_out3, stats1.errortime_out3);
        else $display("Hint: Output '%s' has no mismatches.", "out3");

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
