`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_number = 0; int tb_errtime_number = 0; bit tb_en_number = 1;
    int tb_err_zero = 0; int tb_errtime_zero = 0; bit tb_en_zero = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic mode;
    wire  [3:0] number_ref;
    wire  [3:0] number_dut;
    wire  zero_ref;
    wire  zero_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(number_ref),
        .zero(zero_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(number_dut),
        .zero(zero_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_number && $isunknown(number_ref)) tb_refx++;
        if (tb_en_number && (number_ref !== (number_ref ^ number_dut ^ number_ref))) begin
            if (tb_err_number == 0) tb_errtime_number = $time;
            tb_err_number++;
            tb_any = 1'b1;
        end
        if (tb_en_zero && $isunknown(zero_ref)) tb_refx++;
        if (tb_en_zero && (zero_ref !== (zero_ref ^ zero_dut ^ zero_ref))) begin
            if (tb_err_zero == 0) tb_errtime_zero = $time;
            tb_err_zero++;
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
        rst_n = 1; mode = 1;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        #2 rst_n = 1;
        repeat (25) @(posedge clk);
        @(posedge clk) mode <= 0;
        repeat (25) @(posedge clk);
        // direction changes around 0 and 9
        repeat (300) @(posedge clk) mode <= ($urandom_range(0,2) != 0) ? mode : ~mode;
        repeat (600) begin
            @(posedge clk) mode <= $urandom;
            if ($urandom_range(0,79) == 0) begin
                #($urandom_range(1,8)) rst_n = 0;
                repeat ($urandom_range(0,2)) @(posedge clk) mode <= $urandom;
                #($urandom_range(1,8)) rst_n = 1;
            end
        end
        repeat (5) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", tb_err_number, tb_errtime_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
        if (tb_err_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", tb_err_zero, tb_errtime_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
