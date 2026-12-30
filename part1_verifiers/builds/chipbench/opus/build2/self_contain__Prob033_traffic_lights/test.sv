`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_clock = 0; int tb_errtime_clock = 0; bit tb_en_clock = 1;
    int tb_err_red = 0; int tb_errtime_red = 0; bit tb_en_red = 1;
    int tb_err_yellow = 0; int tb_errtime_yellow = 0; bit tb_en_yellow = 1;
    int tb_err_green = 0; int tb_errtime_green = 0; bit tb_en_green = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic pass_request;
    wire  [7:0] clock_ref;
    wire  [7:0] clock_dut;
    wire  red_ref;
    wire  red_dut;
    wire  yellow_ref;
    wire  yellow_dut;
    wire  green_ref;
    wire  green_dut;


    // wait until the reference shows green with the given clock value, then request for n cycles
    task automatic tb_request_at(input logic [7:0] v, input int n);
        int k;
        k = 0;
        while (!(green_ref === 1'b1 && clock_ref == v) && k < 400) begin @(posedge clk); k++; end
        pass_request <= 1'b1;
        repeat (n) @(posedge clk);
        pass_request <= 1'b0;
    endtask


    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_ref),
        .red(red_ref),
        .yellow(yellow_ref),
        .green(green_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_dut),
        .red(red_dut),
        .yellow(yellow_dut),
        .green(green_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_clock && $isunknown(clock_ref)) tb_refx++;
        if (tb_en_clock && (clock_ref !== (clock_ref ^ clock_dut ^ clock_ref))) begin
            if (tb_err_clock == 0) tb_errtime_clock = $time;
            tb_err_clock++;
            tb_any = 1'b1;
        end
        if (tb_en_red && $isunknown(red_ref)) tb_refx++;
        if (tb_en_red && (red_ref !== (red_ref ^ red_dut ^ red_ref))) begin
            if (tb_err_red == 0) tb_errtime_red = $time;
            tb_err_red++;
            tb_any = 1'b1;
        end
        if (tb_en_yellow && $isunknown(yellow_ref)) tb_refx++;
        if (tb_en_yellow && (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref))) begin
            if (tb_err_yellow == 0) tb_errtime_yellow = $time;
            tb_err_yellow++;
            tb_any = 1'b1;
        end
        if (tb_en_green && $isunknown(green_ref)) tb_refx++;
        if (tb_en_green && (green_ref !== (green_ref ^ green_dut ^ green_ref))) begin
            if (tb_err_green == 0) tb_errtime_green = $time;
            tb_err_green++;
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
        rst_n = 1; pass_request = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        #2 rst_n = 1;
        repeat (160) @(posedge clk);          // two full red-green-yellow cycles without requests
        // requests at different points of the green phase
        tb_request_at(8'd60, 1);              // first green cycle
        tb_request_at(8'd59, 1);
        tb_request_at(8'd11, 1);              // 11 > 10: shortened to 10
        tb_request_at(8'd10, 1);              // 10: unchanged
        tb_request_at(8'd5, 3);
        tb_request_at(8'd30, 20);             // long request
        repeat (100) @(posedge clk);
        // requests during red and yellow have no effect
        repeat (150) @(posedge clk) pass_request <= (red_ref === 1'b1 || yellow_ref === 1'b1);
        @(posedge clk) pass_request <= 0;
        // reset in the middle of a green phase
        tb_request_at(8'd40, 0);
        #2 rst_n = 0;
        @(posedge clk);
        #3 rst_n = 1;
        repeat (20) @(posedge clk);
        #4 rst_n = 0;
        #2 rst_n = 1;
        // random requests
        repeat (3000) begin
            @(posedge clk) pass_request <= ($urandom_range(0,29) == 0);
            if ($urandom_range(0,499) == 0) begin
                #($urandom_range(1,8)) rst_n = 0;
                repeat ($urandom_range(0,2)) @(posedge clk) pass_request <= $urandom;
                #($urandom_range(1,8)) rst_n = 1;
            end
        end
        repeat (5) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_clock) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clock", tb_err_clock, tb_errtime_clock);
        else $display("Hint: Output '%s' has no mismatches.", "clock");
        if (tb_err_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", tb_err_red, tb_errtime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        if (tb_err_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", tb_err_yellow, tb_errtime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (tb_err_green) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "green", tb_err_green, tb_errtime_green);
        else $display("Hint: Output '%s' has no mismatches.", "green");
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
