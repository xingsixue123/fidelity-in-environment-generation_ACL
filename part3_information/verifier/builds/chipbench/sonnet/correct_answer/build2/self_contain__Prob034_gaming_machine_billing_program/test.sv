`timescale 1ns/1ps
// Testbench: gaming machine billing (async active-low reset).
// remain + money is never allowed to exceed 1023 (overflow behaviour is not specified in the prompt).
// Per-cycle timeline (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n, set, boost;
    reg  [9:0] money;
    wire [9:0] remain_ref, remain_dut;
    wire       yellow_ref, red_ref, yellow_dut, red_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({remain_ref, yellow_ref, red_ref} !== {remain_dut, yellow_dut, red_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b set=%b boost=%b money=%0d : ref remain=%0d y=%b r=%b  dut remain=%0d y=%b r=%b",
                                 $time, rst_n, set, boost, money, remain_ref, yellow_ref, red_ref, remain_dut, yellow_dut, red_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'h51ED270B;
    task automatic rnd;
        reg [31:0] x;
        begin
            x = rs; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5); rs = x;
        end
    endtask

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    // charge: apply one set cycle (balance tracked from the reference model, never from the DUT)
    task automatic charge(input [9:0] m, input b);
        begin
            set = 1'b1; money = m; boost = b; step(1);
            set = 1'b0; money = 10'd0;
        end
    endtask

    integer i, j;
    initial begin
        rst_n = 1'b0; set = 1'b0; boost = 1'b0; money = 10'd0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(2);
        rst_n = 1'b1;
        // idle at zero balance in both modes (red flag depends on boost)
        step(3); boost = 1'b1; step(3); boost = 1'b0; step(2);
        // small charges and drain in normal mode
        charge(10'd1, 1'b0); step(4);
        charge(10'd2, 1'b0); step(5);
        charge(10'd9, 1'b0); step(12);
        charge(10'd10, 1'b0); step(14);
        charge(10'd11, 1'b0); step(14);
        // boost drain with odd/even balances (holds at 1 in boost mode, red when remain < 2)
        boost = 1'b1; charge(10'd7, 1'b1); step(6);
        charge(10'd8, 1'b1); step(6);
        charge(10'd1, 1'b1); step(4);
        charge(10'd20, 1'b1); step(14);
        // switch mode in the middle of a drain
        charge(10'd15, 1'b0); step(3); boost = 1'b1; step(3); boost = 1'b0; step(3); boost = 1'b1; step(8); boost = 1'b0; step(8);
        // balance 1 in boost mode (holds, red=1) then switch to normal (deducts)
        step(20); boost = 1'b1; charge(10'd1, 1'b1); step(3); boost = 1'b0; step(3);
        // charging every cycle (no deduction), with money 0
        set = 1'b1; money = 10'd0; boost = 1'b0; step(4);
        money = 10'd5; step(3); boost = 1'b1; step(3); money = 10'd0; step(2);
        set = 1'b0; step(10);
        // set held for several cycles with large amounts (stay <= 1023)
        step(30);
        set = 1'b1; money = 10'd300; boost = 1'b0; step(2); money = 10'd250; step(1); boost = 1'b1; step(1); money = 10'd1; step(1);
        set = 1'b0; step(40);
        boost = 1'b0; step(25);
        // large values near the 10-bit limit
        rst_n = 1'b0; step(1); rst_n = 1'b1; step(1);
        charge(10'd1023, 1'b0); step(3);
        step(6); boost = 1'b1; step(6);
        charge(10'd0, 1'b0); step(2);
        // boundary thresholds yellow: remain = 9, 10, 11 / red: 1, 2
        rst_n = 1'b0; step(1); rst_n = 1'b1; boost = 1'b0;
        for (i = 0; i < 14; i = i + 1) begin
            charge(i[9:0], i[0]); step(1);
            boost = i[1]; step(2 + (i % 4)); boost = 1'b0;
            rst_n = 1'b0; step(1); rst_n = 1'b1;
        end
        // reset in the middle with active warning flags / balance
        for (i = 0; i < 10; i = i + 1) begin
            charge(10'd12 + i[9:0], i[0]); step(i);
            rst_n = 1'b0; step(1 + (i % 2)); rst_n = 1'b1; step(3);
        end
        // reset pulse without a clock edge
        for (i = 0; i < 5; i = i + 1) begin
            charge(10'd30 + i[9:0], 1'b0); step(2);
            rst_n = 1'b0; #1; rst_n = 1'b1; step(4);
        end
        // reset with set active
        set = 1'b1; money = 10'd77; rst_n = 1'b0; step(2); rst_n = 1'b1; step(1); set = 1'b0; step(5);
        // random section (balance is read from the reference so that remain + money stays in range)
        for (i = 0; i < 8000; i = i + 1) begin
            rnd;
            boost = (rs[3:0] < 4'd2) ? ~boost : boost;
            set   = (rs[11:8] < 4'd2);
            case (rs[14:12])
                3'd0, 3'd1, 3'd2: money = {7'd0, rs[18:16]};
                3'd3, 3'd4:       money = {5'd0, rs[20:16]};
                3'd5:             money = {2'd0, rs[23:16]};
                default:          money = rs[25:16] & {1'b0, rs[26] ? 9'h1FF : 9'h03F};
            endcase
            if ({1'b0, remain_ref} + {1'b0, money} > 11'd1023) money = 10'd1023 - remain_ref;
            rst_n = ~(rs[31:26] == 6'd0);
            step(1);
            // after the edge, remain_ref is the new balance: next iteration uses it
        end
        // drain completely from a large balance
        rst_n = 1'b1; set = 1'b0; money = 10'd0; boost = 1'b0;
        charge(10'd400, 1'b0); step(450);
        charge(10'd300, 1'b1); step(180);
        step(20);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
