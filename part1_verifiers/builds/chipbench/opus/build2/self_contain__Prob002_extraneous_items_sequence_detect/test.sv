`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_match = 0; int tb_errtime_match = 0; bit tb_en_match = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic a;
    wire  match_ref;
    wire  match_dut;


    task automatic tb_send(input logic [31:0] bits, input int n);   // MSB of the n bits first
        for (int i = n - 1; i >= 0; i--) @(posedge clk) a <= bits[i];
    endtask


    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_match && $isunknown(match_ref)) tb_refx++;
        if (tb_en_match && (match_ref !== (match_ref ^ match_dut ^ match_ref))) begin
            if (tb_err_match == 0) tb_errtime_match = $time;
            tb_err_match++;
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
        rst_n = 1; a = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (2) @(posedge clk) a <= $urandom;
        #2 rst_n = 1;
        // all eight middle values
        for (int m = 0; m < 8; m++) begin
            tb_send({3'b011, m[2:0], 3'b110}, 9);
            tb_send(2'b00, 2);
        end
        tb_send(18'b011_101_110_011_000_110, 18);   // back to back
        tb_send(9'b111_000_110, 9);                 // near misses
        tb_send(9'b011_000_111, 9);
        tb_send(9'b001_000_110, 9);
        tb_send(9'b011_000_010, 9);
        tb_send(12'b011_011_011_011, 12);
        tb_send(12'b011_110_110_110, 12);           // overlapping occurrences
        repeat (3) @(posedge clk) a <= 0;
        // pattern completed just before an asynchronous reset (registered halves must be cleared)
        tb_send(9'b011_010_110, 9);
        #2 rst_n = 0;
        @(posedge clk) a <= 0;
        #3 rst_n = 1;
        tb_send(9'b011_010_110, 9);
        @(posedge clk) a <= 0;
        #2 rst_n = 0;
        #4 rst_n = 1;
        repeat (3) @(posedge clk) a <= 0;
        repeat (400) begin
            if ($urandom_range(0,2) == 0) tb_send({3'b011, 3'($urandom), 3'b110}, 9);
            else tb_send($urandom, $urandom_range(1,12));
            if ($urandom_range(0,49) == 0) begin
                #($urandom_range(1,8)) rst_n = 0;
                repeat ($urandom_range(0,2)) @(posedge clk) a <= $urandom;
                #($urandom_range(1,8)) rst_n = 1;
            end
        end
        repeat (3) @(posedge clk) a <= 0;
        $finish;
    end

    final begin
        if (tb_err_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", tb_err_match, tb_errtime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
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
