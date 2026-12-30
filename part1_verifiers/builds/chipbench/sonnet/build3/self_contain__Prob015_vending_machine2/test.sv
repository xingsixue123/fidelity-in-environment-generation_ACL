`timescale 1ns/1ps
// Testbench: vending machine (0.5 / 1 yuan coins, beverages 1.5 / 2.5 yuan, change of one 0.5 yuan coin).
// d1/d2 are level inputs sampled at the rising edge, outputs are combinational in (amount, sel), and the
// asynchronous active-low reset must clear amount and outputs at once: everything is compared at every 1 ns sample.
module tb;
    reg  clk = 0;
    always #5 clk = ~clk;       // posedge at 5, 15, ...

    reg  rst, d1, d2, sel;
    wire o1_r, o2_r, o3_r, o1_d, o2_d, o3_d;

    RefModule ref_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(o1_r), .out2(o2_r), .out3(o3_r));
    TopModule dut_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(o1_d), .out2(o2_d), .out3(o3_d));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({o1_r, o2_r, o3_r} !== {o1_d, o2_d, o3_d}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b d1=%b d2=%b sel=%b exp out=%b%b%b got %b%b%b",
                                 $time, rst, d1, d2, sel, o1_r, o2_r, o3_r, o1_d, o2_d, o3_d);
                end
            end
        end
    end

    // ---- helpers (called at posedge+2) ----
    task cyc(input a, input b, input s);     // inputs for the next rising edge
        begin d1 = a; d2 = b; sel = s; @(posedge clk); #2; end
    endtask

    task cyc_late(input a, input b, input s); // junk until after the falling edge, correct at the rising edge
        begin
            d1 = ~a; d2 = ~b; sel = ~s;
            #5;
            d1 = a; d2 = b; sel = s;
            @(posedge clk); #2;
        end
    endtask

    // asynchronous reset pulse starting a ns after posedge+2, lasting h ns; returns at a posedge+2
    task pulse(input integer a, input integer h);
        integer hh;
        begin
            hh = h;
            if (((2 + a) % 10) == 0) a = a + 1;
            if (((2 + a + hh) % 10) == 0) hh = hh + 1;
            #(a);
            rst = 0;
            #(hh);
            rst = 1;
            @(posedge clk); #2;
        end
    endtask

    integer i, k, m;
    reg [31:0] lf;
    reg ra, rb, rs;
    initial begin
        rst = 1; d1 = 0; d2 = 0; sel = 0;
        #1 rst = 0;
        repeat (2) @(posedge clk);
        #2 rst = 1;
        chk = 1;
        @(posedge clk); #2;

        // ---- directed, beverage 1 (sel=0): price 3 half-yuan units ----
        cyc(0,0,0); cyc(0,0,0);
        cyc(1,0,0); cyc(1,0,0); cyc(1,0,0);     // amount 3 -> out1 only (no change)
        cyc(0,0,0);                             // dispensing cycle (inputs idle), amount -> 0
        cyc(0,0,0);
        cyc(0,1,0); cyc(0,1,0);                 // amount 4 -> out1 + out3
        cyc(0,0,0); cyc(0,0,0);
        cyc(1,0,0); cyc(0,1,0);                 // amount 3 -> out1 (no change)
        cyc(1,1,0);                             // coins presented in the dispensing cycle are NOT counted
        cyc(0,0,0); cyc(0,0,0);
        cyc(1,0,0); cyc(1,0,0); cyc(0,1,0);     // 1+1+2 = 4 -> out1 + out3
        cyc(1,0,0); cyc(1,0,0); cyc(0,0,0);     // dispensing cycle with coin present (d1) - ignored
        cyc(0,0,0); cyc(0,0,0);
        // d1 and d2 both high: only d1 counts
        cyc(1,1,0); cyc(1,1,0); cyc(1,1,0);     // 3 -> out1 only (if d2 had counted we'd have change)
        cyc(0,0,0); cyc(0,0,0);
        // ---- directed, beverage 2 (sel=1): price 5 ----
        cyc(0,1,1); cyc(0,1,1);                 // 4: nothing yet for beverage 2
        cyc(1,0,1);                             // 5 -> out2 exact
        cyc(0,0,1);
        cyc(0,0,1);
        cyc(0,1,1); cyc(0,1,1); cyc(0,1,1);     // 6 -> out2 + out3
        cyc(0,0,1); cyc(0,0,1);
        cyc(1,0,1); cyc(1,0,1); cyc(1,0,1); cyc(1,0,1);   // 4 -> not yet (sel=1)
        cyc(1,0,1);                             // 5 -> out2
        cyc(1,0,1);                             // (coin in dispensing cycle ignored)
        cyc(0,0,1); cyc(0,0,1);
        cyc(1,1,1); cyc(1,1,1); cyc(1,1,1); cyc(1,1,1); cyc(1,1,1);   // 5 via d1 priority
        cyc(0,0,1);
        cyc(0,0,1);
        // ---- selection switches while money is waiting ----
        cyc(0,1,1); cyc(0,1,1);                 // 4, sel=1 -> nothing
        cyc(0,0,1);                             // still nothing
        cyc(0,0,0);                             // sel->0: 4>=3 -> out1 + out3 (combinational on sel)
        cyc(0,0,0);                             // amount now 0
        cyc(0,1,0); cyc(0,0,1);                 // 2 (sel0) then sel1 (2<5)
        cyc(0,1,1); cyc(0,1,1);                 // 4, 6 -> out2+out3 in the cycle with amount 6
        cyc(0,0,0);                             // sel->0 with amount 6: out1 + out3
        cyc(0,0,0);
        cyc(1,0,0); cyc(0,0,0); cyc(1,0,1); cyc(0,1,1); cyc(1,1,0); cyc(0,0,0);   // 1, 1+... (sel flipping)
        cyc(0,0,0); cyc(0,0,0);
        // ---- async reset in the middle of things ----
        cyc(1,0,0); cyc(1,0,0);                 // amount 2
        pulse(1, 2);                            // async glitch between edges: amount must clear
        cyc(1,0,0);                             // would be 3 without the reset -> now 1
        cyc(0,0,0); cyc(0,0,0);                 // no dispense expected
        cyc(0,1,0); cyc(0,1,0);                 // 4 -> out1+out3 shown in this cycle...
        pulse(1, 1);                            // ...reset kills outputs at once and clears the amount
        cyc(0,0,0); cyc(0,0,0);
        cyc(0,1,1); cyc(0,1,1); cyc(0,1,1);     // 6 -> out2+out3
        pulse(6, 2);                            // reset during the dispensing cycle, before the edge
        cyc(0,0,1); cyc(0,0,1);
        // reset held over edges while coins are presented
        cyc(1,0,0); cyc(1,0,0);
        rst = 0; d1 = 1; d2 = 1; @(posedge clk); #2; @(posedge clk); #2; #3 rst = 1; #1;
        @(posedge clk); #2;
        cyc(1,0,0); cyc(1,0,0); cyc(0,0,0);     // 2 -> nothing
        cyc(0,0,0); cyc(0,0,0);

        // ---- random ----
        lf = 32'hC0FFEE11;
        for (k = 0; k < 12; k = k + 1) begin
            for (i = 0; i < 400; i = i + 1) begin
                lf = {lf[30:0], lf[31] ^ lf[21] ^ lf[1] ^ lf[0]};
                m = k % 4;
                case (m)
                    0: begin ra = lf[3]; rb = lf[5]; rs = lf[9]; end                // dense coins, random sel
                    1: begin ra = lf[3] & lf[4]; rb = lf[5] & lf[6]; rs = lf[9] & lf[10]; end   // sparse coins, mostly sel=0
                    2: begin ra = lf[3] & lf[4]; rb = lf[5] & lf[6]; rs = lf[9] | lf[10]; end   // sparse, mostly sel=1
                    3: begin ra = lf[3] | lf[4]; rb = 1'b0; rs = lf[9]; end        // only half-yuan coins
                endcase
                if (k >= 8) cyc_late(ra, rb, rs); else cyc(ra, rb, rs);
                if (lf[22:15] == 8'd7) pulse(1 + lf[2:0] % 7, 1 + lf[5:3] * 3);
                if (lf[22:15] == 8'd8) begin
                    rst = 0; repeat (1 + lf[1:0]) @(posedge clk);
                    #2 rst = 1; #1; @(posedge clk); #2;
                end
            end
        end
        cyc(0,0,0); cyc(0,0,0);
        #20;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
