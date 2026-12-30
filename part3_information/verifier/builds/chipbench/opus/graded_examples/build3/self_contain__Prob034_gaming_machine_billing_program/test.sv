`timescale 1 ps/1 ps
`default_nettype wire

// clk: rising edges at 5, 15, 25, ..., falling edges at 10, 20, ...; samples 1 unit before every edge
// (t = 4 mod 5). Inputs change 1..3 units after a rising edge; rst_n only at t = 1..3 mod 5.
// The balance never overflows 10 bits (sum > 1023 is not defined by the spec): money is limited
// to 1023 - remain whenever set is driven high.
module tb_stim (
    input              clk,
    input        [9:0] rem_ref,    // reference balance, used only to steer the stimulus
    output logic       rst_n,
    output logic [9:0] money,
    output logic       set,
    output logic       boost
);
    task automatic wait_safe();
        while (($time % 5) < 1 || ($time % 5) > 3) #1;
    endtask

    task automatic rst_pulse(input int pre, input int len);
        #(pre); wait_safe(); rst_n = 1'b0;
        #(len); wait_safe(); rst_n = 1'b1;
    endtask

    function automatic logic [9:0] lim(input logic [9:0] m);
        int room;
        room = 1023 - rem_ref;
        return (m > room) ? room[9:0] : m;
    endfunction

    // one clock cycle with the given inputs (applied shortly after the rising edge, held to the next one)
    task automatic cyc(input logic s, input logic [9:0] m, input logic b);
        @(posedge clk);
        #($urandom_range(1, 3));
        set = s; boost = b;
        money = s ? lim(m) : m;
    endtask

    // charge so that the balance becomes v (if v >= current balance), in one set cycle
    task automatic charge_to(input logic [9:0] v, input logic b);
        @(posedge clk);
        #($urandom_range(1, 3));
        set = 1'b1; boost = b;
        money = (v >= rem_ref) ? v - rem_ref : 10'd0;
    endtask

    int i, k, v;
    initial begin
        rst_n = 1'b1;                     // outputs undefined before the first reset
        set = 1'b0; boost = 1'b0; money = 10'd0;
        #2  rst_n = 1'b0;
        #20 rst_n = 1'b1;                 // t = 22, between edges
        repeat (3) cyc(0, 10'd5, 0);      // empty balance, normal mode: hold 0, red
        repeat (3) cyc(0, 10'd5, 1);      // empty balance, boost mode
        cyc(1, 10'd12, 0);                // charge 12
        repeat (14) cyc(0, 10'd0, 0);     // count down through yellow (9..1) to 0, red
        cyc(1, 10'd11, 1);                // charge in boost mode: no deduction that cycle
        repeat (8) cyc(0, 10'd0, 1);      // 11 -> 9 -> ... -> 1 -> hold 1 (red in boost)
        repeat (2) cyc(0, 10'd0, 0);      // 1 -> 0 in normal mode
        cyc(1, 10'd1, 1);                 // 1 in boost: holds
        repeat (3) cyc(0, 10'd0, 1);
        cyc(0, 10'd0, 0);
        cyc(1, 10'd2, 1);                 // 2 in boost -> 0
        repeat (3) cyc(0, 10'd0, 1);
        cyc(1, 10'd0, 0);                 // set with money 0: no deduction

        // every small balance 0..12 in both modes, with mode switching
        for (v = 0; v <= 12; v++)
            for (k = 0; k < 4; k++) begin
                charge_to(v, k[0]);
                cyc(0, 10'd0, k[0]);
                cyc(0, 10'd0, k[1]);
                cyc(0, 10'd0, ~k[0]);
            end
        // yellow boundaries 10 / 9 and 1 / 0 with deductions and charges
        charge_to(10'd11, 0); repeat (3) cyc(0, 0, 0);
        charge_to(10'd12, 0); repeat (3) cyc(0, 0, 1);
        charge_to(10'd10, 0); cyc(1, 10'd1, 0); repeat (3) cyc(0, 0, 0);

        // large balances (no overflow): up to 1023 and back down
        charge_to(10'd1000, 0);
        cyc(1, 10'd23, 1);                // exactly 1023
        repeat (20) cyc(0, 0, 1);
        cyc(1, 10'd40, 0);
        repeat (10) cyc(0, 0, 0);
        // consecutive charging cycles (no deduction while set is held)
        repeat (6) cyc(1, 10'd3, 1);
        repeat (6) cyc(1, 10'd0, 0);
        // long countdown in both modes to empty
        repeat (300) cyc(0, 0, 1);
        charge_to(10'd200, 0);
        repeat (250) cyc(0, 0, 0);

        // asynchronous resets in the middle of operation
        charge_to(10'd50, 1);
        repeat (5) cyc(0, 0, 1);
        rst_pulse(2, 3);                  // asserted and released between two edges
        repeat (3) cyc(0, 0, 0);
        charge_to(10'd5, 0);
        cyc(0, 0, 0);
        rst_pulse(1, 27);                 // held over several edges with set/boost active
        cyc(1, 10'd9, 1);
        repeat (3) cyc(0, 0, 1);
        @(posedge clk); #2 set = 1'b1; money = 10'd30; boost = 1'b0;
        rst_pulse(1, 12);                 // reset while set is active
        repeat (5) cyc(0, 0, 0);

        // random operation, small balances (frequent warnings)
        for (i = 0; i < 3000; i++) begin
            if (rem_ref < 15 && $urandom_range(0, 5) == 0)
                cyc(1, $urandom_range(0, 14), $urandom_range(0, 1));
            else if ($urandom_range(0, 20) == 0)
                cyc(1, $urandom_range(0, 6), $urandom_range(0, 1));
            else
                cyc(0, $urandom, ($urandom_range(0, 3) == 0) ? ~boost : boost);
            if ($urandom_range(0, 300) == 0) rst_pulse($urandom_range(0, 3), $urandom_range(1, 25));
        end
        // random operation, wide value range
        for (i = 0; i < 3000; i++) begin
            if ($urandom_range(0, 8) == 0)
                cyc(1, $urandom, $urandom_range(0, 1));
            else
                cyc(0, $urandom, $urandom_range(0, 1));
            if ($urandom_range(0, 400) == 0) rst_pulse($urandom_range(0, 3), $urandom_range(1, 25));
        end
        repeat (5) cyc(0, 0, 0);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_remain = 0, errortime_remain = 0;
    int errors_yellow = 0, errortime_yellow = 0;
    int errors_red = 0, errortime_red = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic       rst_n, set, boost;
    logic [9:0] money;
    logic [9:0] remain_ref, remain_dut;
    logic       yellow_ref, yellow_dut, red_ref, red_dut;

    tb_stim stim1 (.clk(clk), .rem_ref(remain_ref), .rst_n(rst_n), .money(money), .set(set), .boost(boost));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

    wire tb_match = ({remain_ref, yellow_ref, red_ref} ===
                     ({remain_ref, yellow_ref, red_ref} ^ {remain_dut, yellow_dut, red_dut} ^ {remain_ref, yellow_ref, red_ref}));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (!tb_match) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            if (remain_ref !== (remain_ref ^ remain_dut ^ remain_ref)) begin
                if (errors_remain == 0) errortime_remain = $time;
                errors_remain++;
            end
            if (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref)) begin
                if (errors_yellow == 0) errortime_yellow = $time;
                errors_yellow++;
            end
            if (red_ref !== (red_ref ^ red_dut ^ red_ref)) begin
                if (errors_red == 0) errortime_red = $time;
                errors_red++;
            end
            #5;
        end
    end

    final begin
        if (errors_remain) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "remain", errors_remain, errortime_remain);
        else $display("Hint: Output '%s' has no mismatches.", "remain");
        if (errors_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", errors_yellow, errortime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (errors_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", errors_red, errortime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
