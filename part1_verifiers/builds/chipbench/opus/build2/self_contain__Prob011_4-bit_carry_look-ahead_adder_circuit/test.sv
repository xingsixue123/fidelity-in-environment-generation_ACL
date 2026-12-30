`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_S = 0; int tb_errtime_S = 0; bit tb_en_S = 1;
    int tb_err_CO = 0; int tb_errtime_CO = 0; bit tb_en_CO = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic [3:0] A_in;
    logic [3:0] B_in;
    logic C_1;
    wire  [3:0] S_ref;
    wire  [3:0] S_dut;
    wire  CO_ref;
    wire  CO_dut;

    RefModule good1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_ref),
        .CO(CO_ref) );

    TopModule top_module1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_dut),
        .CO(CO_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_S && $isunknown(S_ref)) tb_refx++;
        if (tb_en_S && (S_ref !== (S_ref ^ S_dut ^ S_ref))) begin
            if (tb_err_S == 0) tb_errtime_S = $time;
            tb_err_S++;
            tb_any = 1'b1;
        end
        if (tb_en_CO && $isunknown(CO_ref)) tb_refx++;
        if (tb_en_CO && (CO_ref !== (CO_ref ^ CO_dut ^ CO_ref))) begin
            if (tb_err_CO == 0) tb_errtime_CO = $time;
            tb_err_CO++;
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
        A_in = 0; B_in = 0; C_1 = 0;
        tb_chk = 1;
        // exhaustive (512 combinations), twice in different orders
        for (int i = 0; i < 512; i++) @(posedge clk) {A_in, B_in, C_1} <= i[8:0];
        for (int i = 511; i >= 0; i--) @(posedge clk) {C_1, B_in, A_in} <= i[8:0];
        repeat (300) @(posedge clk) {A_in, B_in, C_1} <= $urandom;
        @(posedge clk);
        @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_S) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "S", tb_err_S, tb_errtime_S);
        else $display("Hint: Output '%s' has no mismatches.", "S");
        if (tb_err_CO) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "CO", tb_err_CO, tb_errtime_CO);
        else $display("Hint: Output '%s' has no mismatches.", "CO");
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
