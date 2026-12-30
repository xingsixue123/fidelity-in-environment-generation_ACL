`timescale 1ns/1ps
// Gaming machine billing testbench. Stimulus never lets remain + money exceed 1023 (overflow is not specified); the legal
// money range is computed from the reference's current balance.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst_n = 1'b1;
    reg [9:0] money = 10'd0;
    reg set = 1'b0, boost = 1'b0;
    wire [9:0] rem_r, rem_d;
    wire yel_r, red_r, yel_d, red_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(rem_r), .yellow(yel_r), .red(red_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(rem_d), .yellow(yel_d), .red(red_d));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({rem_r, yel_r, red_r} !== {rem_d, yel_d, red_d}) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d remain ref=%0d dut=%0d yellow ref=%b dut=%b red ref=%b dut=%b",
                                          $time, tag, rem_r, rem_d, yel_r, yel_d, red_r, red_d);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    task automatic fe; begin @(posedge clk); #1; end endtask
    task automatic cyc(input integer n); begin repeat (n) fe; end endtask
    // legal maximum money for the next sampling edge
    function integer lim(input integer dummy); begin lim = 1023 - rem_r; end endfunction
    // one cycle with the given inputs (money clamped to the legal range)
    task automatic drive(input s, input b, input integer m);
        begin
            set = s; boost = b;
            money = (m > lim(0)) ? lim(0) : m;
            fe;
        end
    endtask
    task automatic topup(input integer m, input b);   // one-cycle set, then back to idle inputs
        begin drive(1'b1, b, m); set = 1'b0; end
    endtask

    task automatic rst_hold(input integer n);
        begin
            #1 rst_n = 1'b0;
            #0.5 check(10);
            repeat (n) fe;
            rst_n = 1'b1;
            #0.5 check(11);
        end
    endtask
    task automatic rst_glitch;
        begin
            #1 rst_n = 1'b0;
            #0.4 check(12);
            #1.5 rst_n = 1'b1;
            #0.4 check(13);
        end
    endtask
    task automatic rst_late_glitch;
        begin
            #5 rst_n = 1'b0;
            #0.4 check(14);
            #1.6 rst_n = 1'b1;
            #0.4 check(15);
        end
    endtask

    integer i, j, n, m;
    reg [31:0] r;
    initial begin
        #1 rst_n = 1'b0;
        set = 0; boost = 0; money = 10'd5;          // money present but set low, during reset
        cyc(3); rst_n = 1'b1;
        // ---- idle at zero in both modes (red must come up, yellow stay low), money ignored while set=0
        cyc(4); boost = 1; money = 10'd77; cyc(4); boost = 0; cyc(3);
        // ---- normal drain from several amounts down to 0 and beyond (hold)
        for (i = 0; i <= 13; i = i + 1) begin
            topup(i, 1'b0);
            cyc(i + 4);
        end
        topup(11, 1'b0); cyc(14); topup(10, 1'b0); cyc(13); topup(9, 1'b0); cyc(12);
        // ---- boost drain from several amounts (even and odd) down to hold at 0 / 1
        boost = 1;
        for (i = 0; i <= 13; i = i + 1) begin
            topup(i, 1'b1);
            cyc((i + 1) / 2 + 4);
        end
        topup(11, 1'b1); cyc(9); topup(10, 1'b1); cyc(9); topup(9, 1'b1); cyc(9);
        topup(1, 1'b1); cyc(4); topup(2, 1'b1); cyc(4); topup(3, 1'b1); cyc(5);
        boost = 0;
        // ---- balance 1 or 2/3 with mode changes while holding / draining
        for (i = 1; i <= 3; i = i + 1) begin
            for (j = 0; j < 8; j = j + 1) begin
                topup(i, j[0]); boost = j[1]; cyc(1); boost = j[2]; cyc(1); boost = ~j[2]; cyc(4);
            end
        end
        boost = 0;
        // ---- set priority: set active several cycles in a row in both modes (no deduction when set=1), money=0 included
        for (j = 0; j < 4; j = j + 1) begin
            drive(1, j[0], 0); drive(1, j[0], 0); drive(1, j[0], 0);
            drive(1, j[0], 1); drive(1, j[0], 2); drive(1, j[0], 7); drive(1, j[0], 3);
            drive(0, j[0], 100); cyc(5);
            drive(1, j[0], 0); drive(0, j[0], 0);
        end
        // set while balance is below the deduction amount and with money=0
        boost = 1; topup(1, 1'b1); drive(1, 1, 0); drive(1, 1, 0); set = 0; cyc(3); drive(1, 1, 1); set = 0; cyc(3);
        boost = 0; drive(1, 0, 0); set = 0; cyc(3); drive(1, 0, 1); set = 0; cyc(3);
        // ---- crossing the yellow threshold with set: values 8,9,10,11 reached by set from various states
        for (i = 0; i < 20; i = i + 1) begin
            boost = i[0];
            topup(i % 12, i[1]); cyc(2 + (i % 3));
            topup(1 + (i % 11), i[0]); cyc(2);
        end
        // ---- large balances: full-range money, drain in both modes, max balance
        boost = 0;
        topup(1023, 1'b0); cyc(30);
        topup(1023, 1'b0); cyc(5);                         // legal money clamped to 1023 - remain (or 0)
        rst_hold(1); cyc(2);
        topup(1000, 1'b1); topup(23, 1'b1); boost = 1; cyc(520);   // boost drain ~512 cycles to 0/1
        topup(600, 1'b0); topup(400, 1'b0); boost = 0; cyc(20);
        topup(1023, 1'b0); boost = 1; cyc(40); topup(5, 1'b1); boost = 0; cyc(1100);   // normal drain to 0
        // ---- set while boost toggles, near max
        topup(1020, 1'b0); drive(1, 1, 3); drive(0, 1, 3); drive(1, 0, 1); drive(1, 0, 1); set = 0; cyc(8);
        boost = 1; topup(1023, 1'b1); cyc(3);
        rst_hold(1);
        boost = 0;
        // ---- reset at various states
        for (n = 0; n < 30; n = n + 1) begin
            topup(n % 15, n[0]);
            cyc(n % 7);
            set = n[1]; money = n * 3; boost = n[2];
            case (n % 4)
                0: rst_glitch;
                1: rst_hold(1);
                2: rst_late_glitch;
                3: rst_hold(2);
            endcase
            set = 0;
            cyc(2 + (n % 3));
        end
        // ---- random runs: set densities and money distributions, boost probabilities, occasional resets
        for (n = 0; n < 12; n = n + 1) begin
            for (i = 0; i < 1500; i = i + 1) begin
                r = $urandom;
                case (n % 4)
                    0: set = (r[7:0] < 6);
                    1: set = (r[7:0] < 40);
                    2: set = (r[7:0] < 128);
                    3: set = (r[7:0] < 3);
                endcase
                case (n % 3)
                    0: boost = r[8];
                    1: boost = (r[9:8] == 0);
                    2: boost = (r[11:10] != 0);
                endcase
                case (r[14:12])
                    0: m = 0;
                    1: m = r[19:16];                // 0..15
                    2: m = r[21:16];                // 0..63
                    3: m = 1 + (r[17:16]);          // 1..4
                    4: m = r[24:16] ;               // 0..511
                    5: m = (r[27:25] == 0) ? r[9:0] : r[18:16];
                    6: m = 10 - 3 + r[18:16];       // around the yellow threshold
                    7: m = r[9:0];                  // any, clamped
                endcase
                money = (m > lim(0)) ? lim(0) : m;
                if (n >= 8 && r[31:21] < 9) begin
                    case (r[20:19])
                        0: rst_glitch;
                        1: rst_hold(1);
                        2: rst_late_glitch;
                        3: rst_hold(2);
                    endcase
                end else fe;
            end
        end
        set = 0; cyc(20);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #1000000000; $display("TIMEOUT"); $finish; end
endmodule
