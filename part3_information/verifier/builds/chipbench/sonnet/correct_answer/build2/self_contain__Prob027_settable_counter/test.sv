`timescale 1ns/1ps
// Testbench: settable hexadecimal counter (async active-low reset, number lags internal count by one clock).
// Per-cycle timeline (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg       rst_n;
    reg       set;
    reg [3:0] set_num;
    wire       zero_ref,   zero_dut;
    wire [3:0] number_ref, number_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(number_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(number_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({zero_ref, number_ref} !== {zero_dut, number_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b set=%b set_num=%h : ref zero=%b number=%h  dut zero=%b number=%h",
                                 $time, rst_n, set, set_num, zero_ref, number_ref, zero_dut, number_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    // private PRNG (xorshift32)
    reg [31:0] rs = 32'h2545F491;
    task automatic rnd;
        reg [31:0] x;
        begin
            x = rs; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5); rs = x;
        end
    endtask

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    integer i, j;
    initial begin
        rst_n = 1'b0; set = 1'b0; set_num = 4'd0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        set = 1'b1; set_num = 4'd7;        // set while in reset: reset must win
        step(2);
        set = 1'b0;
        step(1);
        rst_n = 1'b1;
        step(40);                           // free running: wraps F->0 several times
        // single-cycle set with every value
        for (i = 0; i < 16; i = i + 1) begin
            set = 1'b1; set_num = i[3:0]; step(1);
            set = 1'b0; step(3 + (i % 5));
        end
        // set held for several cycles with changing values
        set = 1'b1; set_num = 4'd5; step(1); set_num = 4'd0; step(1); set_num = 4'd0; step(2);
        set_num = 4'hF; step(1); set_num = 4'h0; step(1); set = 1'b0; step(20);
        // set to 0 and F back to back
        set = 1'b1; set_num = 4'd0; step(1); set = 1'b0; step(2);
        set = 1'b1; set_num = 4'hF; step(1); set = 1'b0; step(4);
        // asynchronous reset in the middle of a cycle, at different counter phases
        for (i = 0; i < 12; i = i + 1) begin
            step(i + 1);
            rst_n = 1'b0; step(1 + (i % 3));
            rst_n = 1'b1; step(6);
        end
        // reset pulse that contains no clock edge
        for (i = 0; i < 4; i = i + 1) begin
            step(2 + i);
            rst_n = 1'b0; #1; rst_n = 1'b1;
            step(6);
        end
        // reset with set active, release with set active
        set = 1'b1; set_num = 4'd9;
        rst_n = 1'b0; step(2); rst_n = 1'b1; step(2); set = 1'b0; step(10);
        // random section
        for (i = 0; i < 3000; i = i + 1) begin
            rnd;
            set     = (rs[7:5] == 3'd0) || (rs[7:5] == 3'd1 && rs[11]);
            set_num = rs[19:16];
            rst_n   = ~(rs[31:25] == 7'd0);
            step(1);
            if (rs[24:22] == 3'd0 && !rst_n) begin rst_n = 1'b1; end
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
