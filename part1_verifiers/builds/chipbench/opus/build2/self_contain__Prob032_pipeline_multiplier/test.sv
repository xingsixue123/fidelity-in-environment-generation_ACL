`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_mul_out = 0; int tb_errtime_mul_out = 0; bit tb_en_mul_out = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic [3:0] mul_a;
    logic [3:0] mul_b;
    wire  [7:0] mul_out_ref;
    wire  [7:0] mul_out_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_mul_out && $isunknown(mul_out_ref)) tb_refx++;
        if (tb_en_mul_out && (mul_out_ref !== (mul_out_ref ^ mul_out_dut ^ mul_out_ref))) begin
            if (tb_err_mul_out == 0) tb_errtime_mul_out = $time;
            tb_err_mul_out++;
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
        rst_n = 1; mul_a = 0; mul_b = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        #2 rst_n = 1;
        // all 256 products back to back (new operands every cycle)
        for (int i = 0; i < 256; i++) @(posedge clk) {mul_a, mul_b} <= i[7:0];
        repeat (500) @(posedge clk) begin mul_a <= $urandom; mul_b <= $urandom; end
        // asynchronous reset with products in flight. Operands are 0 while in reset and the reset covers
        // at least one clock edge, so a design whose stage-1 registers have no reset also shows 0 after
        // the release (only mul_out has to be cleared immediately).
        repeat (10) begin
            repeat ($urandom_range(1,20)) @(posedge clk) begin mul_a <= $urandom; mul_b <= $urandom; end
            #($urandom_range(1,8)) begin rst_n = 0; mul_a = 0; mul_b = 0; end
            repeat ($urandom_range(1,2)) @(posedge clk);
            #($urandom_range(1,8)) rst_n = 1;
        end
        repeat (200) @(posedge clk) begin mul_a <= $urandom; mul_b <= $urandom; end
        repeat (4) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_mul_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mul_out", tb_err_mul_out, tb_errtime_mul_out);
        else $display("Hint: Output '%s' has no mismatches.", "mul_out");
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
