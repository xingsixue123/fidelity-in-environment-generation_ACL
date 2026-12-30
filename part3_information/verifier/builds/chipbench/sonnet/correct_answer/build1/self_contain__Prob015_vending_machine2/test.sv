`timescale 1ns/1ps
// Testbench: vending machine. Outputs are combinational in (amount, sel) and reset is asynchronous,
// so every clock cycle is sampled four times:
//   t0+1 (after the edge), t0+4 (after inputs d1/d2/sel and rst changed at t0+3),
//   t0+7 (after sel and rst changed again at t0+6), t0+9 (just before the next edge).
// (ra,rb): rst=ra from t0+3, rst=rb from t0+6.  sel = sa from t0+3, sb from t0+6.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst, d1, d2, sel;
    wire r_o1, r_o2, r_o3, d_o1, d_o2, d_o3;

    RefModule ref_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(r_o1), .out2(r_o2), .out3(r_o3));
    TopModule dut   (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(d_o1), .out2(d_o2), .out3(d_o3));

    integer seed   = 32'h7a3c19e5;
    integer errors = 0;
    integer nsamp  = 0;
    reg     chk    = 1'b0;

    function integer rn(input integer m);
        integer x;
        begin
            x  = $random(seed);
            x  = x & 32'h7fffffff;
            rn = x % m;
        end
    endfunction

    task sample;
        begin
            if (chk) begin
                nsamp = nsamp + 1;
                if ({r_o1, r_o2, r_o3} !== {d_o1, d_o2, d_o3}) begin
                    errors = errors + 1;
                    if (errors <= 8)
                        $display("ERR t=%0d rst=%b d1=%b d2=%b sel=%b ref=%b%b%b | dut=%b%b%b", $time, rst, d1, d2, sel,
                                 r_o1, r_o2, r_o3, d_o1, d_o2, d_o3);
                end
            end
        end
    endtask

    task step(input ra, input rb, input a1, input a2, input sa, input sb);
        begin
            @(posedge clk);
            #1 sample;
            #2 begin rst = ra; d1 = a1; d2 = a2; sel = sa; end
            #1 sample;
            #2 begin rst = rb; sel = sb; end
            #1 sample;
            #2 sample;
        end
    endtask

    task cyc(input a1, input a2, input s);          // ordinary cycle
        step(1'b1, 1'b1, a1, a2, s, s);
    endtask

    task rcyc(input integer p1, input integer p2, input integer ps, input integer pchg);
        reg x1, x2, sa, sb;
        begin
            x1 = (rn(100) < p1);
            x2 = (rn(100) < p2);
            sa = (rn(100) < ps);
            sb = (rn(100) < pchg) ? ~sa : sa;
            step(1'b1, 1'b1, x1, x2, sa, sb);
        end
    endtask

    task rrst(input integer p1, input integer p2, input integer ps);   // random reset event
        reg x1, x2, sa;
        integer m;
        begin
            x1 = (rn(100) < p1);
            x2 = (rn(100) < p2);
            sa = (rn(100) < ps);
            m = rn(4);
            case (m)
                0: step(1'b0, 1'b0, x1, x2, sa, sa);
                1: step(1'b0, 1'b1, x1, x2, sa, sa);
                2: step(1'b1, 1'b0, x1, x2, sa, ~sa);
                default: begin step(1'b0, 1'b0, x1, x2, sa, sa); step(1'b0, 1'b0, x1, x2, ~sa, ~sa); end
            endcase
        end
    endtask

    integer i, a, b, s, k;

    initial begin
        rst = 1'b1; d1 = 1'b0; d2 = 1'b0; sel = 1'b0;
        #2 rst = 1'b0;
        #1 chk = 1'b1;
        // reset held, with inputs toggling (amount must stay 0, outputs 0)
        step(1'b0, 1'b0, 1'b1, 1'b0, 1'b0, 1'b0);
        step(1'b0, 1'b0, 1'b0, 1'b1, 1'b1, 1'b1);
        step(1'b0, 1'b0, 1'b1, 1'b1, 1'b0, 1'b1);
        // release, nothing inserted
        cyc(0, 0, 0); cyc(0, 0, 1); cyc(0, 0, 0);
        // beverage 1: three 0.5 coins, then selection stays
        cyc(1, 0, 0); cyc(1, 0, 0); cyc(1, 0, 0); cyc(0, 0, 0); cyc(0, 0, 0); cyc(0, 0, 0);
        // beverage 1: 1 + 0.5 (exactly 1.5)
        cyc(0, 1, 0); cyc(1, 0, 0); cyc(0, 0, 0); cyc(0, 0, 0);
        // beverage 1 with 2 yuan (change 0.5)
        cyc(0, 1, 0); cyc(0, 1, 0); cyc(0, 0, 0); cyc(0, 0, 0);
        // beverage 1: 1 + 1 +... coins during the purchase cycle must not be counted
        cyc(0, 1, 0); cyc(1, 0, 0); cyc(1, 1, 0); cyc(1, 1, 0); cyc(0, 0, 0); cyc(0, 0, 0);
        // beverage 2: five 0.5 coins
        for (i = 0; i < 5; i = i + 1) cyc(1, 0, 1);
        cyc(0, 0, 1); cyc(0, 0, 1);
        // beverage 2: 1+1+0.5, 1+1+1 (change), 1+0.5+1
        cyc(0, 1, 1); cyc(0, 1, 1); cyc(1, 0, 1); cyc(0, 0, 1); cyc(0, 0, 1);
        cyc(0, 1, 1); cyc(0, 1, 1); cyc(0, 1, 1); cyc(0, 0, 1); cyc(0, 0, 1);
        cyc(0, 1, 1); cyc(1, 0, 1); cyc(0, 1, 1); cyc(0, 0, 1); cyc(0, 0, 1);
        // both coin inputs high: only d1 counts
        cyc(1, 1, 1); cyc(1, 1, 1); cyc(1, 1, 1); cyc(0, 0, 1); cyc(1, 1, 1); cyc(0, 0, 1); cyc(0, 0, 1); cyc(0, 0, 1);
        cyc(1, 1, 0); cyc(1, 1, 0); cyc(1, 1, 0); cyc(0, 0, 0); cyc(0, 0, 0);
        // held coin levels (no edge detection): d1 high for many cycles, d2 high for many cycles
        for (i = 0; i < 12; i = i + 1) cyc(1, 0, 0);
        for (i = 0; i < 12; i = i + 1) cyc(1, 0, 1);
        for (i = 0; i < 12; i = i + 1) cyc(0, 1, 0);
        for (i = 0; i < 12; i = i + 1) cyc(0, 1, 1);
        // amount 1.5 / 2.0 / 2.5 / 3.0 present, sel switched in the middle of the cycle
        for (a = 1; a <= 6; a = a + 1) begin
            for (s = 0; s < 4; s = s + 1) begin
                for (i = 0; i < a; i = i + 1) cyc(1, 0, 1);         // coins with sel=1 (no purchase until amount 2.5)
                cyc(0, 0, s[0]);
                step(1'b1, 1'b1, 1'b0, 1'b0, s[0], s[1]);          // sel changes mid-cycle
                step(1'b1, 1'b1, 1'b0, 1'b0, ~s[0], s[0]);
                cyc(0, 0, 0); cyc(0, 0, 1); cyc(0, 0, 0);
                cyc(0, 0, 1);
            end
        end
        // reset (all styles) at every amount, with and without a purchase pending
        for (k = 0; k < 4; k = k + 1)
            for (a = 0; a <= 6; a = a + 1)
                for (s = 0; s < 4; s = s + 1) begin
                    cyc(0, 0, 1); cyc(0, 0, 1);
                    for (i = 0; i < a; i = i + 1) cyc(1, 0, 1);
                    case (k)
                        0: begin step(1'b0, 1'b0, 1'b0, 1'b0, s[0], s[1]); step(1'b0, 1'b0, 1'b1, 1'b0, s[1], s[0]); end
                        1: step(1'b0, 1'b1, 1'b1, 1'b1, s[0], s[1]);
                        2: begin step(1'b1, 1'b0, 1'b0, 1'b1, s[0], s[1]); step(1'b0, 1'b0, 1'b0, 1'b0, s[0], s[0]); end
                        default: begin step(1'b0, 1'b1, 1'b0, 1'b0, s[0], s[0]); step(1'b0, 1'b1, 1'b0, 1'b0, s[1], s[1]); end
                    endcase
                    cyc(0, 0, 0); cyc(0, 0, 1); cyc(1, 0, 0); cyc(1, 0, 0); cyc(1, 0, 0); cyc(0, 0, 1); cyc(0, 0, 0);
                end
        // random
        for (i = 0; i < 15000; i = i + 1) begin
            if (rn(1000) < 15) rrst(40, 40, 50);
            else rcyc(35, 30, 50, 10);
        end
        for (i = 0; i < 10000; i = i + 1) begin
            if (rn(1000) < 3) rrst(30, 20, 50);
            else rcyc(25, 15, 60, 0);
        end
        for (i = 0; i < 10000; i = i + 1) begin
            if (rn(1000) < 40) rrst(50, 50, 50);
            else rcyc(50, 50, 30, 30);
        end
        for (i = 0; i < 6000; i = i + 1) rcyc(15, 8, 85, 4);
        cyc(0, 0, 0); cyc(0, 0, 1);
        #1 $finish;
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, nsamp);
endmodule
