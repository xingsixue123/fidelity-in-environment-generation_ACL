`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_second = 0; int tb_errtime_second = 0; bit tb_en_second = 1;
    int tb_err_minute = 0; int tb_errtime_minute = 0; bit tb_en_minute = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    wire  [5:0] second_ref;
    wire  [5:0] second_dut;
    wire  [5:0] minute_ref;
    wire  [5:0] minute_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_ref),
        .minute(minute_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_dut),
        .minute(minute_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_second && $isunknown(second_ref)) tb_refx++;
        if (tb_en_second && (second_ref !== (second_ref ^ second_dut ^ second_ref))) begin
            if (tb_err_second == 0) tb_errtime_second = $time;
            tb_err_second++;
            tb_any = 1'b1;
        end
        if (tb_en_minute && $isunknown(minute_ref)) tb_refx++;
        if (tb_en_minute && (minute_ref !== (minute_ref ^ minute_dut ^ minute_ref))) begin
            if (tb_err_minute == 0) tb_errtime_minute = $time;
            tb_err_minute++;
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
        rst_n = 1;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        #2 rst_n = 1;
        repeat (150) @(posedge clk);
        // asynchronous reset in the middle of counting
        #3 rst_n = 0;
        @(posedge clk);
        #4 rst_n = 1;
        // run until the pause (60 minutes) and stay paused for a while
        repeat (60 * 60 + 200) @(posedge clk);
        // reset releases the pause
        #3 rst_n = 0;
        #4 rst_n = 1;
        repeat (200) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_second) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "second", tb_err_second, tb_errtime_second);
        else $display("Hint: Output '%s' has no mismatches.", "second");
        if (tb_err_minute) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "minute", tb_err_minute, tb_errtime_minute);
        else $display("Hint: Output '%s' has no mismatches.", "minute");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
