`timescale 1 ps/1 ps
// The design must contain the provided decoder_38 module (the testbench does not define it).

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_D = 0; int tb_errtime_D = 0; bit tb_en_D = 1;
    int tb_err_Co = 0; int tb_errtime_Co = 0; bit tb_en_Co = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic A;
    logic B;
    logic Ci;
    wire  D_ref;
    wire  D_dut;
    wire  Co_ref;
    wire  Co_dut;

    RefModule good1 (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_ref),
        .Co(Co_ref) );

    TopModule top_module1 (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_dut),
        .Co(Co_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_D && $isunknown(D_ref)) tb_refx++;
        if (tb_en_D && (D_ref !== (D_ref ^ D_dut ^ D_ref))) begin
            if (tb_err_D == 0) tb_errtime_D = $time;
            tb_err_D++;
            tb_any = 1'b1;
        end
        if (tb_en_Co && $isunknown(Co_ref)) tb_refx++;
        if (tb_en_Co && (Co_ref !== (Co_ref ^ Co_dut ^ Co_ref))) begin
            if (tb_err_Co == 0) tb_errtime_Co = $time;
            tb_err_Co++;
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
        A = 0; B = 0; Ci = 0;
        tb_chk = 1;
        // exhaustive, in order and in reverse order
        for (int i = 0; i < 8; i++) @(posedge clk) {A, B, Ci} <= i[2:0];
        for (int i = 7; i >= 0; i--) @(posedge clk) {A, B, Ci} <= i[2:0];
        // every transition between two input combinations
        for (int i = 0; i < 8; i++)
            for (int j = 0; j < 8; j++) begin
                @(posedge clk) {A, B, Ci} <= i[2:0];
                @(posedge clk) {A, B, Ci} <= j[2:0];
            end
        repeat (200) @(posedge clk) {A, B, Ci} <= $urandom;
        @(posedge clk);
        @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_D) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "D", tb_err_D, tb_errtime_D);
        else $display("Hint: Output '%s' has no mismatches.", "D");
        if (tb_err_Co) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Co", tb_err_Co, tb_errtime_Co);
        else $display("Hint: Output '%s' has no mismatches.", "Co");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #100000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
