`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_remain = 0; int tb_errtime_remain = 0; bit tb_en_remain = 1;
    int tb_err_yellow = 0; int tb_errtime_yellow = 0; bit tb_en_yellow = 1;
    int tb_err_red = 0; int tb_errtime_red = 0; bit tb_en_red = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic [9:0] money;
    logic set;
    logic boost;
    wire  [9:0] remain_ref;
    wire  [9:0] remain_dut;
    wire  yellow_ref;
    wire  yellow_dut;
    wire  red_ref;
    wire  red_dut;


    // yellow/red: reset value not specified -> not compared while rst_n=0 and before the first
    // rising edge after the release. remain + money never exceeds 1023 (overflow unspecified).
    bit tb_lights = 0;
    always_comb begin tb_en_yellow = tb_lights; tb_en_red = tb_lights; end
    always @(negedge rst_n) tb_lights = 0;
    always @(posedge clk) if (rst_n) tb_lights <= 1;

    // inputs change 1 ps after the rising edge
    task automatic tb_cycle(input int pset, input int pboost, input int maxm);
        @(posedge clk); #1;
        set = ($urandom_range(0,99) < pset);
        boost = ($urandom_range(0,99) < pboost);
        money = $urandom_range(0, maxm);
        if (32'(remain_ref) + 32'(money) > 1023) money = 1023 - remain_ref;
    endtask


    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_ref),
        .yellow(yellow_ref),
        .red(red_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_dut),
        .yellow(yellow_dut),
        .red(red_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_remain && $isunknown(remain_ref)) tb_refx++;
        if (tb_en_remain && (remain_ref !== (remain_ref ^ remain_dut ^ remain_ref))) begin
            if (tb_err_remain == 0) tb_errtime_remain = $time;
            tb_err_remain++;
            tb_any = 1'b1;
        end
        if (tb_en_yellow && $isunknown(yellow_ref)) tb_refx++;
        if (tb_en_yellow && (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref))) begin
            if (tb_err_yellow == 0) tb_errtime_yellow = $time;
            tb_err_yellow++;
            tb_any = 1'b1;
        end
        if (tb_en_red && $isunknown(red_ref)) tb_refx++;
        if (tb_en_red && (red_ref !== (red_ref ^ red_dut ^ red_ref))) begin
            if (tb_err_red == 0) tb_errtime_red = $time;
            tb_err_red++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    always @(negedge clk) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        rst_n = 1; money = 0; set = 0; boost = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        #2 rst_n = 1;
        repeat (3) tb_cycle(0, 0, 0);               // empty: red
        // charge 15, play normal mode down to 0 (yellow below 10, red at 0)
        @(posedge clk); #1 set = 1; money = 15;
        repeat (20) tb_cycle(0, 0, 0);
        // charge 13, boost mode: 13 -> 1 (odd: holds at 1, red in boost)
        @(posedge clk); #1 set = 1; money = 13; boost = 1;
        repeat (10) tb_cycle(0, 100, 0);
        repeat (3) tb_cycle(0, 0, 0);
        // charging with set and boost at the same time: charge wins, no deduction
        @(posedge clk); #1 set = 1; money = 5; boost = 1;
        @(posedge clk); #1 set = 1; money = 0; boost = 0;
        repeat (10) tb_cycle(0, 50, 0);
        // balance exactly 1 / 2 with boost toggling
        @(posedge clk); #1 set = 1; money = 2;
        repeat (6) tb_cycle(0, 50, 0);
        // reset with money inside
        @(posedge clk); #1 set = 1; money = 700;
        repeat (3) tb_cycle(0, 50, 0);
        #2 rst_n = 0;
        @(posedge clk);
        #3 rst_n = 1;
        repeat (3000) tb_cycle(8, 40, 40);
        repeat (500) tb_cycle(2, 70, 300);
        repeat (500) tb_cycle(30, 30, 1023);        // reaches the top of the range
        repeat (20) begin
            repeat ($urandom_range(5,60)) tb_cycle(10, 40, 30);
            #($urandom_range(1,8)) rst_n = 0;
            repeat ($urandom_range(0,2)) @(posedge clk);
            #($urandom_range(1,8)) rst_n = 1;
        end
        repeat (5) tb_cycle(0, 0, 0);
        $finish;
    end

    final begin
        if (tb_err_remain) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "remain", tb_err_remain, tb_errtime_remain);
        else $display("Hint: Output '%s' has no mismatches.", "remain");
        if (tb_err_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", tb_err_yellow, tb_errtime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (tb_err_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", tb_err_red, tb_errtime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
