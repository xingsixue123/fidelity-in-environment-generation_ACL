// Testbench for the gaming machine billing program (Prob034).
// Cycle based: edge P, sample A at P+2, drive new inputs at P+3, sample B at P+8.
// remain is compared in every sample (also during reset: must be 0).  yellow/red have no stated reset value, so they are
// not compared from reset assertion until the first clock edge after reset release (afterwards they are fully defined).
// remain + money is kept below 1024 (overflow behaviour is not specified).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg  [9:0] money;
    reg        set, boost;
    wire [9:0] remain_ref, remain_dut;
    wire       yellow_ref, yellow_dut, red_ref, red_dut;

    integer errors  = 0;
    integer samples = 0;
    reg     mask_yr = 1;   // yellow/red masked

    RefModule good1 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

    task check;
        input [255:0] tag;
        reg bad;
        begin
            samples = samples + 1;
            bad = (remain_ref !== remain_dut);
            if (!mask_yr && (yellow_ref !== yellow_dut || red_ref !== red_dut)) bad = 1;
            if (bad) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t (%0s): remain ref=%0d dut=%0d  yellow ref=%b dut=%b  red ref=%b dut=%b  (set=%b money=%0d boost=%b rst_n=%b)",
                             $time, tag, remain_ref, remain_dut, yellow_ref, yellow_dut, red_ref, red_dut, set, money, boost, rst_n);
            end
        end
    endtask

    task cycle;   // at P+3
        begin
            #5 check("B");
            @(posedge clk);
            if (rst_n) mask_yr = 0;
            #2 check("A");
            #1;
        end
    endtask

    // drive one cycle; money is clipped so that remain+money < 1024
    task step;
        input        s;
        input [9:0]  m;
        input        b;
        reg [10:0] sum;
        begin
            set = s; boost = b; money = m;
            sum = {1'b0, remain_ref} + {1'b0, m};
            if (s && sum > 11'd1023) money = 10'd1023 - remain_ref;
            cycle;
        end
    endtask

    task idle;
        input integer n;
        input b;
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) step(0, $urandom, b);
        end
    endtask

    // asynchronous pulse that misses all edges
    task rst_pulse;
        begin
            set = 0; mask_yr = 1;
            rst_n = 0;
            #1; fork begin #1; check("pulse-asserted"); end join_none
            #3 rst_n = 1;
            #1; fork begin #1; check("pulse-released"); end join_none
            @(posedge clk);
            mask_yr = 0;
            #2 check("A");
            #1;
        end
    endtask

    task rst_hold;
        input integer n;
        integer i;
        begin
            set = 0; mask_yr = 1;
            rst_n = 0;
            #1; fork begin #1; check("hold-asserted"); end join_none
            for (i = 0; i < n; i = i + 1) begin boost = $urandom; money = $urandom; cycle; end
            rst_n = 1;
            #1; fork begin #1; check("hold-released"); end join_none
        end
    endtask

    task rst_late;   // reset low across an edge, released at P+8
        begin
            set = 0; mask_yr = 1;
            rst_n = 0;
            #1; fork begin #1; check("late-asserted"); end join_none
            #4 check("late-held");
            rst_n = 1;
            #1; fork begin #1; check("late-released"); end join_none
            @(posedge clk);
            mask_yr = 0;
            #2 check("A");
            #1;
        end
    endtask

    integer i, j, k, e, pm;
    reg [9:0] m;
    initial begin
        rst_n = 1; set = 0; money = 0; boost = 0;
        #1 rst_n = 0;
        #1; fork begin #1; check("init-reset"); end join_none
        @(posedge clk);
        #2 check("A");
        #1;
        cycle; cycle;
        rst_n = 1;
        #1; fork begin #1; check("released"); end join_none

        // balance 0: both modes, red must be on, yellow off
        idle(3, 0); idle(3, 1); idle(2, 0);
        // set with money 0 does nothing
        step(1, 0, 0); step(1, 0, 1); idle(2, 0);
        // normal countdown from 5
        step(1, 5, 0); idle(8, 0);
        // boost countdown from 7 (odd): 7,5,3,1, then holds at 1
        step(1, 7, 1); idle(7, 1); idle(2, 0); idle(2, 1);
        // boost countdown from 8 (even)
        step(1, 8, 1); idle(6, 1);
        // boundaries around 10 (yellow), normal and boost
        step(1, 12, 0); idle(14, 0);
        step(1, 12, 1); idle(8, 1);
        step(1, 11, 0); idle(13, 0);
        step(1, 10, 0); idle(12, 0);
        step(1, 9, 0); idle(12, 0);
        step(1, 10, 1); idle(7, 1);
        step(1, 9, 1); idle(7, 1);
        step(1, 3, 1); idle(4, 1);        // 3 -> 1 -> hold
        step(1, 2, 1); idle(3, 1);        // 2 -> 0
        step(1, 1, 1); idle(3, 1);        // 1 -> hold (red)
        step(1, 1, 0); idle(3, 0);
        // set has priority: no deduction in a set cycle (both modes, with money 0 too)
        step(1, 20, 0);
        for (i = 0; i < 6; i = i + 1) step(1, i, 0);
        for (i = 0; i < 6; i = i + 1) step(1, i, 1);
        for (i = 0; i < 4; i = i + 1) step(1, 0, i[0]);
        idle(30, 0);
        // alternating set / no set, boost toggling every cycle at small balances
        step(1, 6, 0);
        for (i = 0; i < 30; i = i + 1) step(i % 3 == 0, 1 + (i % 4), i[0]);
        idle(20, 1); idle(20, 0);
        for (i = 0; i < 40; i = i + 1) begin step(1, 2, 0); step(0, 0, i[0]); step(0, 0, ~i[0]); end
        // large balances (10-bit range), up to the 1023 limit
        step(1, 1000, 0); step(1, 23, 0); idle(5, 0); step(1, 0, 1); idle(3, 1);
        idle(480, 0); idle(260, 1);
        step(1, 1023, 1); idle(100, 1); step(1, 900, 0); idle(10, 0);
        // yellow window run-down at both boost settings from large values
        step(1, 40, 0); idle(45, 0);
        step(1, 40, 1); idle(25, 1);
        step(1, 41, 1); idle(25, 1);

        // resets (with non-zero balance, yellow/red set) : remain must clear at once
        for (k = 0; k < 24; k = k + 1) begin
            step(1, 3 + k, k[0]);
            idle(k % 4, k[1]);
            case (k % 3)
                0: rst_pulse;
                1: rst_hold(1 + (k % 3));
                2: rst_late;
            endcase
            idle(3, 0);
            idle(2, 1);
        end

        // random epochs with different mixes
        for (e = 0; e < 40; e = e + 1) begin
            pm = (e % 5);
            for (j = 0; j < 120; j = j + 1) begin
                case (pm)
                    0: m = $urandom % 8;
                    1: m = $urandom % 20;
                    2: m = $urandom % 64;
                    3: m = $urandom;
                    default: m = ($urandom % 2) ? $urandom % 4 : $urandom % 300;
                endcase
                // set rarely so the balance runs down through the yellow/red zone
                step((($urandom % 100) < (e % 2 ? 6 : 15)), m, (($urandom % 100) < 45) ^ (j % 17 < 4));
            end
            if (e % 4 == 3) begin
                case ((e / 4) % 3) 0: rst_pulse; 1: rst_hold(2); 2: rst_late; endcase
            end
        end
        idle(20, 0);
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %1d out of %1d samples", errors, samples);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
