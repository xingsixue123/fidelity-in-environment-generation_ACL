`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_match = 0; int tb_errtime_match = 0; bit tb_en_match = 1;
    int tb_err_not_match = 0; int tb_errtime_not_match = 0; bit tb_en_not_match = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic data;
    wire  match_ref;
    wire  match_dut;
    wire  not_match_ref;
    wire  not_match_dut;


    task automatic tb_send(input logic [5:0] bits);   // one 6-bit group, MSB first
        for (int i = 5; i >= 0; i--) @(posedge clk) data <= bits[i];
    endtask


    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_ref),
        .not_match(not_match_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_dut),
        .not_match(not_match_dut) );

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
        if (tb_en_not_match && $isunknown(not_match_ref)) tb_refx++;
        if (tb_en_not_match && (not_match_ref !== (not_match_ref ^ not_match_dut ^ not_match_ref))) begin
            if (tb_err_not_match == 0) tb_errtime_not_match = $time;
            tb_err_not_match++;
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
        rst_n = 1; data = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (2) @(posedge clk) data <= $urandom;
        #2 rst_n = 1;
        tb_send(6'b011100);
        tb_send(6'b011100);
        tb_send(6'b111100);      // first bit wrong
        tb_send(6'b011100);
        tb_send(6'b011101);      // last bit wrong
        tb_send(6'b001100);
        tb_send(6'b011000);
        tb_send(6'b000111);      // would match if groups overlapped: 000111 00 ...
        tb_send(6'b000011);
        tb_send(6'b100111);
        // each single-bit error position
        for (int k = 0; k < 6; k++) tb_send(6'b011100 ^ (6'b1 << k));
        // asynchronous reset in the middle of a group restarts the grouping
        tb_send(6'b011100);
        @(posedge clk) data <= 0;
        @(posedge clk) data <= 1;
        #2 rst_n = 0;
        @(posedge clk) data <= 1;
        #3 rst_n = 1;
        tb_send(6'b011100);
        tb_send(6'b011100);
        // reset while a result is being shown
        @(posedge clk) data <= 0;
        #2 rst_n = 0;
        #4 rst_n = 1;
        repeat (300) begin
            case ($urandom_range(0,3))
                0, 1: tb_send(6'b011100);
                2: tb_send(6'b011100 ^ (6'b1 << $urandom_range(0,5)));
                default: tb_send($urandom);
            endcase
            if ($urandom_range(0,39) == 0) begin
                repeat ($urandom_range(0,5)) @(posedge clk) data <= $urandom;
                #($urandom_range(1,8)) rst_n = 0;
                repeat ($urandom_range(0,2)) @(posedge clk) data <= $urandom;
                #($urandom_range(1,8)) rst_n = 1;
            end
        end
        repeat (3) @(posedge clk) data <= 0;
        $finish;
    end

    final begin
        if (tb_err_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", tb_err_match, tb_errtime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        if (tb_err_not_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "not_match", tb_err_not_match, tb_errtime_not_match);
        else $display("Hint: Output '%s' has no mismatches.", "not_match");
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
