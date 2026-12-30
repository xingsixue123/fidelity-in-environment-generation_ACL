`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_lcm_out = 0; int tb_errtime_lcm_out = 0; bit tb_en_lcm_out = 1;
    int tb_err_mcd_out = 0; int tb_errtime_mcd_out = 0; bit tb_en_mcd_out = 1;
    int tb_err_vld_out = 0; int tb_errtime_vld_out = 0; bit tb_en_vld_out = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic [7:0] A;
    logic [7:0] B;
    logic vld_in;
    wire  [15:0] lcm_out_ref;
    wire  [15:0] lcm_out_dut;
    wire  [7:0] mcd_out_ref;
    wire  [7:0] mcd_out_dut;
    wire  vld_out_ref;
    wire  vld_out_dut;


    // Transaction-level checking (the number of iteration cycles depends on the algorithm and
    // is not specified): for every request exactly one vld_out pulse of exactly one cycle; at that
    // cycle lcm_out/mcd_out must equal the reference's (and the mathematically expected) values.
    // vld_out must be 0 at every other sample (no spurious or X pulses).
    bit   tb_busy = 0;                  // request outstanding
    bit   tb_rst_mask = 0;              // vld_out not checked during reset
    bit   tb_dut_prev = 0, tb_ref_prev = 0;
    int   tb_dut_got = 0, tb_ref_got = 0;
    logic [15:0] tb_dut_l, tb_ref_l;
    logic [7:0]  tb_dut_m, tb_ref_m;
    int   tb_e_proto = 0, tb_e_val = 0, tb_e_ref = 0, tb_e_timeout = 0;

    task automatic tb_err(input int kind);
        if (tb_errors == 0) tb_errortime = $time;
        tb_errors++;
        case (kind) 0: tb_e_proto++; 1: tb_e_val++; 2: tb_e_ref++; default: tb_e_timeout++; endcase
    endtask

    always @(negedge clk) if (tb_chk && !tb_rst_mask) begin
        tb_samples++;
        if (vld_out_dut === 1'b1) begin
            if (!tb_busy || tb_dut_got != 0) tb_err(0);       // spurious or second/longer pulse
            else begin tb_dut_got = 1; tb_dut_l = lcm_out_dut; tb_dut_m = mcd_out_dut; end
        end else if (vld_out_dut !== 1'b0) tb_err(0);       // X/Z
        if (vld_out_ref === 1'b1) begin
            if (!tb_busy || tb_ref_got != 0) tb_err(2);
            else begin tb_ref_got = 1; tb_ref_l = lcm_out_ref; tb_ref_m = mcd_out_ref; end
        end
    end

    function automatic logic [7:0] tb_gcd(input logic [7:0] x, input logic [7:0] y);
        while (x != y) if (x > y) x = x - y; else y = y - x;
        return x;
    endfunction

    task automatic tb_txn(input logic [7:0] a, input logic [7:0] b, input int gap);
        int n;
        logic [7:0] g;
        @(posedge clk) begin vld_in <= 1; A <= a; B <= b; end
        tb_busy = 1; tb_dut_got = 0; tb_ref_got = 0;
        @(posedge clk) begin vld_in <= 0; A <= $urandom; B <= $urandom; end
        n = 0;
        while ((tb_dut_got == 0 || tb_ref_got == 0) && n < 800) begin
            @(posedge clk) begin A <= $urandom; B <= $urandom; end
            n++;
        end
        // one more cycle: a pulse longer than one cycle is caught by the monitor
        @(posedge clk);
        tb_busy = 0;
        g = tb_gcd(a, b);
        tb_samples++;
        if (tb_dut_got == 0) tb_err(3);
        else if (tb_dut_l !== tb_ref_l || tb_dut_m !== tb_ref_m) tb_err(1);
        if (tb_ref_got == 0 || tb_ref_m !== g || tb_ref_l !== (16'(a) * 16'(b)) / g) tb_err(2);
        repeat (gap) @(posedge clk) begin A <= $urandom; B <= $urandom; end
    endtask

    task automatic tb_reset(input int k);   // reset k cycles after a request (held over 2 edges)
        @(posedge clk) begin vld_in <= 1; A <= 8'd200; B <= 8'd3; end
        @(posedge clk) vld_in <= 0;
        repeat (k) @(posedge clk);
        #2 rst_n = 0; tb_rst_mask = 1;
        repeat (2) @(posedge clk);
        #3 rst_n = 1; tb_rst_mask = 0;
        repeat (2) @(posedge clk);
    endtask

    final begin
        $display("Hint: protocol errors (missing/extra/long/X vld_out pulses): %0d", tb_e_proto + tb_e_timeout);
        $display("Hint: wrong lcm_out/mcd_out values: %0d", tb_e_val);
        if (tb_e_ref) $display("Hint: reference inconsistencies: %0d", tb_e_ref);
    end


    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_ref),
        .mcd_out(mcd_out_ref),
        .vld_out(vld_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_dut),
        .mcd_out(mcd_out_dut),
        .vld_out(vld_out_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_lcm_out && $isunknown(lcm_out_ref)) tb_refx++;
        if (tb_en_lcm_out && (lcm_out_ref !== (lcm_out_ref ^ lcm_out_dut ^ lcm_out_ref))) begin
            if (tb_err_lcm_out == 0) tb_errtime_lcm_out = $time;
            tb_err_lcm_out++;
            tb_any = 1'b1;
        end
        if (tb_en_mcd_out && $isunknown(mcd_out_ref)) tb_refx++;
        if (tb_en_mcd_out && (mcd_out_ref !== (mcd_out_ref ^ mcd_out_dut ^ mcd_out_ref))) begin
            if (tb_err_mcd_out == 0) tb_errtime_mcd_out = $time;
            tb_err_mcd_out++;
            tb_any = 1'b1;
        end
        if (tb_en_vld_out && $isunknown(vld_out_ref)) tb_refx++;
        if (tb_en_vld_out && (vld_out_ref !== (vld_out_ref ^ vld_out_dut ^ vld_out_ref))) begin
            if (tb_err_vld_out == 0) tb_errtime_vld_out = $time;
            tb_err_vld_out++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        rst_n = 1; A = 0; B = 0; vld_in = 0;
        #1 rst_n = 0;
        tb_rst_mask = 1;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        #2 rst_n = 1; tb_rst_mask = 0;
        repeat (2) @(posedge clk);
        tb_txn(8'd12, 8'd18, 1);
        tb_txn(8'd18, 8'd12, 2);
        tb_txn(8'd7, 8'd7, 1);         // already equal
        tb_txn(8'd1, 8'd1, 1);
        tb_txn(8'd255, 8'd1, 1);       // longest reduction
        tb_txn(8'd1, 8'd255, 3);
        tb_txn(8'd255, 8'd254, 1);     // largest lcm
        tb_txn(8'd128, 8'd64, 1);
        tb_txn(8'd17, 8'd13, 1);
        tb_txn(8'd240, 8'd180, 1);
        // reset in the middle of a computation: the aborted request must not produce a result
        tb_reset(3);
        tb_txn(8'd36, 8'd48, 1);
        repeat (300) tb_txn($urandom_range(1,255), $urandom_range(1,255), $urandom_range(1,3));
        repeat (40) begin
            logic [7:0] g; g = $urandom_range(1,20);
            tb_txn(g * $urandom_range(1,12), g * $urandom_range(1,12), $urandom_range(1,3));
        end
        repeat (3) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_lcm_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "lcm_out", tb_err_lcm_out, tb_errtime_lcm_out);
        else $display("Hint: Output '%s' has no mismatches.", "lcm_out");
        if (tb_err_mcd_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mcd_out", tb_err_mcd_out, tb_errtime_mcd_out);
        else $display("Hint: Output '%s' has no mismatches.", "mcd_out");
        if (tb_err_vld_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "vld_out", tb_err_vld_out, tb_errtime_vld_out);
        else $display("Hint: Output '%s' has no mismatches.", "vld_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
