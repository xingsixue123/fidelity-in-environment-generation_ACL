`timescale 1ns/1ps
// Testbench: gaming machine billing (async active-low reset).
// Stimulus is derived from the REFERENCE balance only, so that the 10-bit sum never overflows (overflow is not
// specified). The `red` output is not compared from the moment reset is asserted until the first clock edge after it
// is released (its reset value is not specified; it is registered from the balance of the previous cycle afterwards).
// Checked every ns: remain, yellow, red (outside the masked window).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg         rst_n;
    reg  [9:0]  money;
    reg         set, boost;
    wire [9:0]  remain_ref, remain_dut;
    wire        yellow_ref, yellow_dut, red_ref, red_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;
    reg     mask_red = 1;

    // red's value is unspecified while reset is applied and until the first edge after release
    always @(negedge rst_n) mask_red = 1;
    always @(posedge clk) if (rst_n === 1'b1) begin #1 mask_red = 0; end

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({remain_ref, yellow_ref} !== {remain_dut, yellow_dut} ||
                    (!mask_red && (red_ref !== red_dut))) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0d rst_n=%b set=%b boost=%b money=%0d exp remain=%0d y=%b r=%b got remain=%0d y=%b r=%b",
                                 $time, rst_n, set, boost, money, remain_ref, yellow_ref, red_ref,
                                 remain_dut, yellow_dut, red_dut);
                end
            end
        end
    end

    task cyc(input integer n);
        begin
            repeat (n) @(posedge clk);
            #2;
        end
    endtask

    task rst_pulse(input integer off, input integer w);
        integer ww;
        begin
            ww = w;
            if (((off + ww) % 10) == 0) ww = ww + 1;
            @(posedge clk);
            #off;
            rst_n = 1'b0;
            #ww;
            rst_n = 1'b1;
        end
    endtask

    // clamp money so remain + money <= 1023 (based on the reference balance)
    function [9:0] clampm(input [9:0] m);
        begin
            if ({1'b0, remain_ref} + {1'b0, m} > 11'd1023) clampm = 10'd1023 - remain_ref;
            else clampm = m;
        end
    endfunction

    // one cycle: set/money/boost for the coming edge
    task step(input s, input [9:0] m, input b);
        begin
            set   = s;
            money = clampm(m);
            boost = b;
            cyc(1);
        end
    endtask

    // drain: n cycles of no set with the given boost
    task drain(input integer n, input b);
        integer q;
        begin
            for (q = 0; q < n; q = q + 1) step(1'b0, 10'd0, b);
        end
    endtask

    integer i, k, j;
    reg [31:0] lfsr;
    reg        bmode;
    initial begin
        rst_n = 1'b0; set = 1'b0; money = 10'd0; boost = 1'b0;
        lfsr = 32'h0034_C0DE;
        bmode = 1'b0;
        cyc(2);
        chk = 1;
        cyc(1);
        rst_n = 1'b1;
        drain(4, 1'b0);                   // empty machine: balance holds at 0 (normal)
        drain(4, 1'b1);                   // empty machine in boost mode
        drain(2, 1'b0);
        // each small amount, drained in normal mode and in boost mode, plus mode change while draining
        for (k = 0; k <= 14; k = k + 1) begin
            step(1'b1, k, 1'b0);
            drain(k + 4, 1'b0);
            step(1'b1, k, 1'b1);
            drain(k / 2 + 4, 1'b1);
            step(1'b1, k, 1'b0);
            drain(2, 1'b1);
            drain(k, 1'b0);
            drain(2, 1'b0);
        end
        // balance 1 in boost mode: holds forever (cannot pay 2), red on, yellow on; then normal mode drains it
        step(1'b1, 10'd1, 1'b1); drain(6, 1'b1); drain(3, 1'b0); drain(3, 1'b1);
        step(1'b1, 10'd3, 1'b1); drain(6, 1'b1); step(1'b1, 10'd8, 1'b1); drain(7, 1'b1);
        // set with money added while balance is around 0/1/2/9/10: all combos of boost
        for (k = 0; k < 40; k = k + 1) begin
            j = (k % 7);
            step(1'b1, (j == 0) ? 10'd0 : (j == 1) ? 10'd1 : (j == 2) ? 10'd2 : (j == 3) ? 10'd9 : (j == 4) ? 10'd10 : (j == 5) ? 10'd11 : 10'd5, k[0]);
            drain(k % 5, k[1]);
            step(1'b1, 10'd1 + (k % 3), k[2]);
            drain(1 + (k % 4), k[0] ^ k[1]);
        end
        // set held for several cycles (adds every cycle), then boost/normal alternate each cycle
        set = 1'b1; money = 10'd3; boost = 1'b0; cyc(5);
        set = 1'b1; money = 10'd4; boost = 1'b1; cyc(3);
        for (i = 0; i < 40; i = i + 1) step(1'b0, 10'd0, i[0]);
        for (i = 0; i < 30; i = i + 1) step(i[1] & i[0], 10'd2, i[2]);
        drain(60, 1'b0);
        // large balances
        step(1'b1, 10'd1000, 1'b0); drain(60, 1'b0); step(1'b1, 10'd23, 1'b1); drain(500, 1'b1);
        drain(520, 1'b0);
        step(1'b1, 10'd1023, 1'b1); step(1'b1, 10'd0, 1'b1); drain(300, 1'b1); drain(200, 1'b0);
        step(1'b1, 10'd1023, 1'b0); drain(1023 - 7, 1'b0); drain(14, 1'b1); drain(10, 1'b0);
        // async resets at different balances / phases
        for (k = 0; k < 20; k = k + 1) begin
            step(1'b1, 10'd5 + 4 * k, k[0]);
            drain(1 + (k % 4), k[1]);
            rst_pulse(1 + (k % 8), 12 + k);
            cyc(1);
            drain(k % 3, k[0]);
            step(k[1], 10'd7, 1'b1);
            drain(3, 1'b0);
        end
        // short reset pulses with no clock edge (also while set is high)
        for (k = 0; k < 8; k = k + 1) begin
            step(1'b1, 10'd20 + k, k[0]);
            drain(1 + k % 3, 1'b0);
            rst_pulse(1 + (k % 4), 3);
            drain(3, k[1]);
        end
        // reset while set is high through the pulse: reset wins; set still high at release
        for (k = 0; k < 4; k = k + 1) begin
            set = 1'b1; money = 10'd6 + k; boost = k[0];
            rst_pulse(2 + k, 15 + k);
            cyc(1);
            set = 1'b0;
            drain(12, k[0]);
        end
        // random stress
        for (i = 0; i < 20000; i = i + 1) begin
            lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            if (lfsr[10:8] < 2) bmode = lfsr[11];
            if (lfsr[23:16] < 4)
                step(1'b1, (lfsr[27:24] < 12) ? {6'd0, lfsr[31:28]} : ((lfsr[27:24] < 15) ? {3'd0, lfsr[19:13]} : lfsr[9:0]), bmode);
            else if (lfsr[23:16] < 6)
                step(1'b1, 10'd0, bmode);
            else
                step(1'b0, lfsr[9:0], bmode);
            if (lfsr[30:24] == 7'h5D) begin
                rst_pulse(1 + (lfsr[13:11] % 8), 1 + (lfsr[16:14] % 8) + (lfsr[17] ? 10 : 0));
                cyc(1);
            end
        end
        drain(30, 1'b0);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #500000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
