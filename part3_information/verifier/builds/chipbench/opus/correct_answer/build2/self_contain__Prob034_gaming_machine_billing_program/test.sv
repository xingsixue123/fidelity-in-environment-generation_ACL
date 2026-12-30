`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change only right after a negedge (or at explicit off-edge times for async reset).
// All outputs are compared 1 ps before every clock edge (both edges).
// Charging never makes remain exceed 1023 (overflow behaviour is not specified).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [9:0] money;
    logic       set, boost;
    wire  [9:0] remain_ref, remain_dut;
    wire        yellow_ref, yellow_dut, red_ref, red_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                           .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_remain = 0, errt_remain = 0;
    int err_yellow = 0, errt_yellow = 0;
    int err_red = 0, errt_red = 0;

    task automatic check();
        samples++;
        if ({remain_ref, yellow_ref, red_ref} !== {remain_dut, yellow_dut, red_dut}) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (remain_ref !== remain_dut) begin
            if (err_remain == 0) errt_remain = $time;
            err_remain++;
        end
        if (yellow_ref !== yellow_dut) begin
            if (err_yellow == 0) errt_yellow = $time;
            err_yellow++;
        end
        if (red_ref !== red_dut) begin
            if (err_red == 0) errt_red = $time;
            err_red++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    integer seed = 34034;
    function automatic int rnd(input int lo, input int hi);
        return lo + ($unsigned($random(seed)) % (hi - lo + 1));
    endfunction

    // play (no charging) for n cycles in the given mode; money is random and must be ignored
    task automatic play(input logic b, input int n);
        repeat (n) begin
            @(negedge clk);
            set = 1'b0; boost = b; money = rnd(0, 1023);
        end
    endtask

    // charge for one cycle (amount clipped so that remain stays <= 1023)
    task automatic charge(input int m, input logic b);
        @(negedge clk);
        set = 1'b1; boost = b;
        if (m > 1023 - remain_ref) m = 1023 - remain_ref;
        money = m;
    endtask

    task automatic run_random(input int n, input int pset, input int pboost, input int maxm);
        repeat (n) begin
            if (rnd(0, 99) < pset) charge(rnd(0, maxm), rnd(0, 99) < pboost);
            else play(rnd(0, 99) < pboost, 1);
        end
    endtask

    initial begin
        rst_n = 1'b1; money = 10'd0; set = 1'b0; boost = 1'b0;
        #1 rst_n = 1'b0;                       // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        play(0, 3); play(1, 3); play(0, 2);    // empty balance in both modes
        charge(1, 0); play(0, 3);
        charge(1, 1); play(1, 3); play(0, 2);  // 1 left in boost mode -> holds
        charge(2, 0); play(1, 3);
        charge(3, 1); play(1, 3); play(0, 2);
        charge(0, 0); charge(0, 1); play(0, 2);
        charge(9, 0); play(0, 4);
        charge(10, 1); play(0, 12);
        charge(11, 0); play(1, 8); play(0, 4);
        charge(12, 1); play(1, 8);
        charge(20, 0); charge(30, 1); charge(5, 0);   // consecutive charges
        play(1, 12); play(0, 6); play(1, 12); play(0, 15);
        // alternate modes near the bottom
        charge(7, 0);
        repeat (6) begin play(1, 1); play(0, 1); end
        charge(8, 1);
        repeat (4) begin play(0, 1); play(1, 1); end
        play(0, 6);
        // large balances, up to the 10-bit maximum
        charge(1000, 0); play(1, 5); charge(1023, 1); play(1, 6); play(0, 4);
        charge(512, 0); play(1, 20);
        run_random(250, 10, 40, 40);
        run_random(150, 30, 50, 15);
        run_random(100, 5, 50, 1023);
        // asynchronous reset asserted between clock edges (shortly after a posedge)
        charge(5, 0); play(0, 2);
        @(posedge clk); #2 rst_n = 1'b0;
        @(negedge clk); set = 1'b0; boost = 1'b0; money = 10'd0;
        @(negedge clk); rst_n = 1'b1;
        play(0, 3);
        charge(15, 1); play(1, 10);
        // short reset pulse that does not overlap any clock edge
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        play(1, 3); charge(4, 0); play(0, 2);
        @(posedge clk); #3 rst_n = 1'b0; #1 rst_n = 1'b1;
        play(0, 2);
        run_random(100, 20, 40, 30);
        // reset held over several edges with charging requested, released at a negedge
        charge(200, 0);
        @(posedge clk); #2 rst_n = 1'b0;
        @(negedge clk); set = 1'b1; money = 10'd33; boost = 1'b1;
        @(negedge clk); set = 1'b0;
        @(negedge clk); rst_n = 1'b1;
        run_random(200, 10, 50, 25);
        #1 $finish;
    end

    final begin
        if (err_remain) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "remain", err_remain, errt_remain);
        else $display("Hint: Output '%s' has no mismatches.", "remain");
        if (err_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", err_yellow, errt_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (err_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", err_red, errt_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
