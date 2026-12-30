`timescale 1ns/1ps
// Testbench: decimal up/down counter with registered zero flag (async active-low reset).
// Per-cycle timeline (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst_n;
    reg  mode;
    wire [3:0] number_ref, number_dut;
    wire       zero_ref,   zero_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({number_ref, zero_ref} !== {number_dut, zero_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b mode=%b : ref number=%0d zero=%b  dut number=%0d zero=%b",
                                 $time, rst_n, mode, number_ref, zero_ref, number_dut, zero_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'h1BADB002;
    task automatic rnd;
        reg [31:0] x;
        begin
            x = rs; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5); rs = x;
        end
    endtask

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    integer i;
    initial begin
        rst_n = 1'b0; mode = 1'b0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(2);
        mode = 1'b1;                       // mode high while still in reset
        step(1);
        rst_n = 1'b1;
        step(25);                          // count up through 9 -> 0 twice
        mode = 1'b0; step(25);             // count down through 0 -> 9 twice
        // direction changes at every point of the range (including right at 0 and 9)
        for (i = 0; i < 24; i = i + 1) begin
            mode = 1'b1; step(i % 12);
            mode = 1'b0; step((i * 5) % 11 + 1);
        end
        // reset starting from different counter values, with each mode, mid-cycle
        for (i = 0; i < 20; i = i + 1) begin
            mode = i[0]; step(i % 11 + 1);
            rst_n = 1'b0; step(1 + (i % 3));
            rst_n = 1'b1; mode = i[1]; step(14);
        end
        // reset pulses without clock edge
        for (i = 0; i < 5; i = i + 1) begin
            mode = 1'b1; step(3 + i);
            rst_n = 1'b0; #1; rst_n = 1'b1;
            step(5);
            mode = 1'b0; step(3 + i);
            rst_n = 1'b0; #1; rst_n = 1'b1;
            step(5);
        end
        // right after reset release count down immediately
        mode = 1'b0; rst_n = 1'b0; step(2); rst_n = 1'b1; step(14);
        mode = 1'b1; rst_n = 1'b0; step(2); rst_n = 1'b1; step(14);
        // random section
        for (i = 0; i < 4000; i = i + 1) begin
            rnd;
            mode  = (rs[3:0] < 4'd7) ? rs[8] : mode;
            rst_n = ~(rs[31:24] == 8'd0);
            step(1);
        end
        rst_n = 1'b1;
        step(20);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
