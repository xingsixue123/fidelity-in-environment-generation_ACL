`timescale 1ns/1ps
// Testbench: vending machine (levels d1/d2, sel, asynchronous active-low rst).
// Timeline per cycle (rel. to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst, d1, d2, sel;
    wire r1, r2, r3, t1, t2, t3;

    RefModule ref_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(r1), .out2(r2), .out3(r3));
    TopModule dut_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(t1), .out2(t2), .out3(t3));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({r1, r2, r3} !== {t1, t2, t3}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b d1=%b d2=%b sel=%b ref=%b%b%b dut=%b%b%b",
                                 $time, rst, d1, d2, sel, r1, r2, r3, t1, t2, t3);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    // deterministic private PRNG
    reg [31:0] seed = 32'h1234ABCD;
    function [31:0] Tb_xs(input [31:0] x);
        reg [31:0] y;
        begin
            y = x; y = y ^ (y << 13); y = y ^ (y >> 17); y = y ^ (y << 5);
            Tb_xs = y;
        end
    endfunction
    task automatic rnd(output [31:0] r);
        begin seed = Tb_xs(seed); r = seed; end
    endtask

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask
    task automatic drive(input a, input b, input s);
        begin d1 = a; d2 = b; sel = s; step(1); end
    endtask

    integer i, k, j;
    reg [31:0] r;
    reg [11:0] pat;
    initial begin
        d1 = 0; d2 = 0; sel = 0;
        rst = 1'b1; #1 rst = 1'b0;           // guaranteed negedge at t=1
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(1);
        rst = 1'b1; step(1);
        // ---- directed: beverage 1 with three 0.5 coins
        drive(1,0,0); drive(1,0,0); drive(1,0,0); drive(0,0,0); drive(0,0,0);
        // ---- exact change: 1+0.5 = 1.5, then 1+1 = 2.0 (change)
        drive(0,1,0); drive(1,0,0); drive(0,0,0); drive(0,0,0);
        drive(0,1,0); drive(0,1,0); drive(0,0,0); drive(0,0,0);
        // ---- beverage 2: 1+1+0.5 = 2.5 ; 1+1+1 = 3.0 ; 0.5*5; 1+1+1+... with coins during dispense
        drive(0,1,1); drive(0,1,1); drive(1,0,1); drive(0,0,1); drive(0,0,1);
        drive(0,1,1); drive(0,1,1); drive(0,1,1); drive(1,0,1); drive(0,0,1); drive(0,0,1);
        drive(1,0,1); drive(1,0,1); drive(1,0,1); drive(1,0,1); drive(1,0,1); drive(1,0,1); drive(1,0,1);
        // both coin inputs high: only d1 counts
        drive(1,1,0); drive(1,1,0); drive(1,1,0); drive(1,1,0); drive(0,0,0);
        // sel changes while money is waiting
        drive(0,1,1); drive(0,1,1); sel = 0; step(1); drive(0,0,0); drive(0,0,1); drive(0,0,1);
        drive(1,0,1); drive(1,0,1); drive(1,0,1); drive(1,0,1); sel = 0; step(1); step(2);
        drive(0,1,1); drive(0,1,1); drive(0,1,1); sel = 0; step(1); d1 = 0; d2 = 0; step(2);
        // coins presented in the dispensing cycle are not counted
        drive(1,0,0); drive(1,0,0); drive(1,0,0); drive(1,0,0); drive(1,0,0); drive(0,0,0);
        // ---- asynchronous reset in the middle of a cycle, while a beverage is being output
        drive(0,1,0); drive(0,1,0); d1 = 0; d2 = 0; step(1);   // amt=4 -> out1 + out3 visible
        rst = 1'b0; step(1);                   // outputs must go low at once
        d1 = 1; step(2);                       // coins during reset are ignored
        rst = 1'b1; d1 = 0; step(2);
        // short reset pulse with no clock edge, amount must be cleared
        drive(0,1,0);                          // amt will be 2 after next edge
        d1 = 0; d2 = 0; step(1);               // amt = 2, nothing output
        rst = 1'b0; #1 rst = 1'b1; step(1);    // pulse of 1 ns, no edge inside
        drive(1,0,0); drive(0,0,0); drive(0,0,0);   // from 0: 0.5 then nothing
        drive(1,0,0); drive(1,0,0); drive(0,0,0); drive(0,0,0);
        // same, while out is active (amt=3,sel=0): pulse then outputs must vanish immediately
        drive(1,0,0); drive(1,0,0); drive(1,0,0); d1 = 0; step(0);
        rst = 1'b0; #1 rst = 1'b1; step(3);
        // ---- exhaustive: every 4-cycle input sequence from reset
        for (i = 0; i < 4096; i = i + 1) begin
            rst = 1'b0; d1 = 0; d2 = 0; step(1);
            rst = 1'b1;
            for (k = 0; k < 4; k = k + 1) begin
                d1 = i[3*k]; d2 = i[3*k+1]; sel = i[3*k+2];
                step(1);
            end
        end
        // ---- random sections with different densities, occasional resets (async, mid-cycle)
        for (j = 0; j < 12; j = j + 1) begin
            for (i = 0; i < 700; i = i + 1) begin
                rnd(r);
                case (j % 4)
                    0: begin d1 = (r[3:0] < 8);  d2 = (r[7:4] < 4);  sel = r[8];    end
                    1: begin d1 = (r[3:0] < 4);  d2 = (r[7:4] < 2);  sel = (r[12:8] == 0) ? ~sel : sel; end
                    2: begin d1 = r[0];           d2 = r[1];          sel = r[2];    end
                    3: begin d1 = (r[3:0] == 0);  d2 = (r[7:4] < 3);  sel = (r[11:8] < 6); end
                endcase
                rst = (r[31:22] != 0);        // ~0.1% async reset assertions
                if (!rst) begin step(1 + r[16]); rst = 1'b1; end
                else step(1);
            end
        end
        step(3);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
    initial begin
        #3000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
