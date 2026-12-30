`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_Q = 0; int tb_errtime_Q = 0; bit tb_en_Q = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    wire  [3:0] Q_ref;
    wire  [3:0] Q_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .Q(Q_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .Q(Q_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_Q && $isunknown(Q_ref)) tb_refx++;
        if (tb_en_Q && (Q_ref !== (Q_ref ^ Q_dut ^ Q_ref))) begin
            if (tb_err_Q == 0) tb_errtime_Q = $time;
            tb_err_Q++;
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
        repeat (40) @(posedge clk);
        for (int k = 1; k <= 9; k++) begin
            repeat (k) @(posedge clk);
            #($urandom_range(1,8)) rst_n = 0;
            repeat ($urandom_range(0,2)) @(posedge clk);
            #($urandom_range(1,8)) rst_n = 1;
        end
        repeat (40) @(posedge clk);
        repeat (20) begin
            repeat ($urandom_range(1,30)) @(posedge clk);
            #($urandom_range(1,8)) rst_n = 0;
            repeat ($urandom_range(0,2)) @(posedge clk);
            #($urandom_range(1,8)) rst_n = 1;
        end
        repeat (20) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_Q) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Q", tb_err_Q, tb_errtime_Q);
        else $display("Hint: Output '%s' has no mismatches.", "Q");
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
