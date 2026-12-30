`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [9:0] money,
    output logic set,
    output logic boost
);

    task automatic play(input int n, input int pset, input int pboost, input int maxmoney);
        repeat (n) begin
            @(posedge clk);
            set <= ($urandom % 100 < pset);
            money <= $urandom % (maxmoney + 1);
            if ($urandom % 100 < 20) boost <= ($urandom % 100 < pboost);
        end
    endtask

    initial begin

        rst_n <= 1'b0; money <= 10'd0; set <= 1'b0; boost <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (3) @(posedge clk);                         // empty balance
        @(posedge clk); set <= 1'b1; money <= 10'd15;
        @(posedge clk); set <= 1'b0; boost <= 1'b0;
        repeat (20) @(posedge clk);                        // drain to 0 in normal mode
        @(posedge clk); set <= 1'b1; money <= 10'd13;
        @(posedge clk); set <= 1'b0; boost <= 1'b1;
        repeat (10) @(posedge clk);                        // boost: 13 -> 1 then hold
        @(posedge clk); boost <= 1'b0;
        repeat (3) @(posedge clk);
        @(posedge clk); set <= 1'b1; money <= 10'd1000;
        @(posedge clk); set <= 1'b1; money <= 10'd100;     // wraps modulo 1024
        @(posedge clk); set <= 1'b0;
        repeat (5) @(posedge clk);
        @(posedge clk); boost <= 1'b1; set <= 1'b1; money <= 10'd1;   // set has priority
        @(posedge clk); set <= 1'b0;
        repeat (40) @(posedge clk);
        @(posedge clk); boost <= 1'b0;
        play(300, 3, 50, 30);
        play(300, 10, 50, 1023);
        play(200, 2, 20, 12);
        play(200, 1, 80, 20);
        #2 rst_n = 1'b0;
        play(3, 50, 50, 100);
        #2 rst_n = 1'b1;
        play(300, 4, 50, 25);
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_remain;
        int errortime_remain;
        int errors_yellow;
        int errortime_yellow;
        int errors_red;
        int errortime_red;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic [9:0] money;
    logic set;
    logic boost;
    logic [9:0] remain_ref;
    logic [9:0] remain_dut;
    logic yellow_ref;
    logic yellow_dut;
    logic red_ref;
    logic red_dut;

    wire match_remain = (remain_ref === (remain_ref ^ remain_dut ^ remain_ref));
    wire match_yellow = (yellow_ref === (yellow_ref ^ yellow_dut ^ yellow_ref));
    wire match_red = (red_ref === (red_ref ^ red_dut ^ red_ref));
    wire tb_match = match_remain & match_yellow & match_red;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .money,
        .set,
        .boost );

    RefModule good1 (
        .clk,
        .rst_n,
        .money,
        .set,
        .boost,
        .remain(remain_ref),
        .yellow(yellow_ref),
        .red(red_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .money,
        .set,
        .boost,
        .remain(remain_dut),
        .yellow(yellow_dut),
        .red(red_dut) );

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
        if (!match_remain) begin
            if (stats1.errors_remain == 0) stats1.errortime_remain = $time;
            stats1.errors_remain = stats1.errors_remain + 1'b1;
        end
        if (!match_yellow) begin
            if (stats1.errors_yellow == 0) stats1.errortime_yellow = $time;
            stats1.errors_yellow = stats1.errors_yellow + 1'b1;
        end
        if (!match_red) begin
            if (stats1.errors_red == 0) stats1.errortime_red = $time;
            stats1.errors_red = stats1.errors_red + 1'b1;
        end
    end

    final begin
        if (stats1.errors_remain) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "remain", stats1.errors_remain, stats1.errortime_remain);
        else $display("Hint: Output '%s' has no mismatches.", "remain");
        if (stats1.errors_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", stats1.errors_yellow, stats1.errortime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (stats1.errors_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", stats1.errors_red, stats1.errortime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");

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
