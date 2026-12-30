`timescale 1 ps/1 ps

// Gaming machine billing: charges of various sizes (also while counting down), normal and boost play
// down to and below the thresholds (remain 0/1/2, yellow band 1..9), boost toggling, asynchronous resets
// (checked immediately). Charges never make remain exceed 1023. red is not compared before the first rising edge
// after a reset (its reset value is not specified).
module tb();
    logic rst_n;
    logic [9:0] money;
    logic set;
    logic boost;
    wire [9:0] remain_ref, remain_dut;
    wire yellow_ref, yellow_dut;
    wire red_ref, red_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

    int errors = 0, samples = 0;
    int errc[3]; int errt[3];
    bit chk_en = 0;
    bit en_remain = 1;
    bit en_yellow = 1;
    bit en_red = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_remain && remain_ref !== 'x && remain_ref !== remain_dut) note(0, bad);
            if (en_yellow && yellow_ref !== 'x && yellow_ref !== yellow_dut) note(1, bad);
            if (en_red && red_ref !== 'x && red_ref !== red_dut) note(2, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    // assert rst_n 2 ps after a falling edge, release it 1..3 or 6..8 ps after a later falling edge
    task automatic async_reset(input int cycles);
        #2 rst_n = 0;
        repeat (cycles) @(negedge clk);
        #($urandom_range(0, 1) ? $urandom_range(1, 3) : $urandom_range(6, 8)) rst_n = 1;
    endtask

    initial begin : stimulus
        rst_n = 0; money = 0; set = 0; boost = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        repeat (3) @(negedge clk);
        repeat (400) begin
            case ($urandom_range(0, 5))
                0: money = $urandom_range(1, 12);
                1: money = $urandom_range(0, 40);
                2: money = $urandom_range(0, 200);
                3: money = 10'd1023 - remain_ref;          // largest charge that does not overflow
                default: money = $urandom_range(0, 25);
            endcase
            if ({1'b0, remain_ref} + {1'b0, money} > 11'd1023) money = 0;
            set = 1; boost = $urandom;
            @(negedge clk);
            set = 0; money = $urandom;
            // play: usually long enough to run the balance down to the warning thresholds
            repeat ($urandom_range(1, (remain_ref > 10'd300 ? 300 : remain_ref) + 15)) begin
                if ($urandom_range(0, 5) == 0) boost = ~boost;
                if ($urandom_range(0, 40) == 0 && remain_ref < 10'd900) begin set = 1; money = $urandom_range(0, 20); end
                else set = 0;
                @(negedge clk);
            end
            set = 0;
            if ($urandom_range(0, 40) == 0) async_reset($urandom_range(0, 2));
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "remain", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "remain");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (errc[2]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", errc[2], errt[2]);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
