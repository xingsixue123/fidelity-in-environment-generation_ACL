`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_B = 0; int tb_errtime_B = 0; bit tb_en_B = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic [7:0] A;
    wire  [15:0] B_ref;
    wire  [15:0] B_dut;

    RefModule good1 (
        .A(A),
        .B(B_ref) );

    TopModule top_module1 (
        .A(A),
        .B(B_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_B && $isunknown(B_ref)) tb_refx++;
        if (tb_en_B && (B_ref !== (B_ref ^ B_dut ^ B_ref))) begin
            if (tb_err_B == 0) tb_errtime_B = $time;
            tb_err_B++;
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
        A = 0;
        tb_chk = 1;
        for (int i = 0; i < 256; i++) @(posedge clk) A <= i[7:0];
        for (int i = 255; i >= 0; i--) @(posedge clk) A <= i[7:0];
        repeat (300) @(posedge clk) A <= $urandom;
        @(posedge clk);
        @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_B) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "B", tb_err_B, tb_errtime_B);
        else $display("Hint: Output '%s' has no mismatches.", "B");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #200000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
