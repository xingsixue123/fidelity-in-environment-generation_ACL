`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    input  [9:0] remain_ref,
    output logic       rst_n,
    output logic [9:0] money,
    output logic       set,
    output logic       boost
);
    // Inputs are changed at the falling edge (the reference balance is settled then).
    // Charges are capped so that remain + money never exceeds 1023 (overflow unspecified).
    int longp;
    int m;

    task tb_drive(input logic s, input int mon, input logic b);
        @(negedge clk) begin
            set   <= s;
            boost <= b;
            if (s) money <= (mon > 1023 - remain_ref) ? 10'(1023 - remain_ref) : 10'(mon);
            else   money <= 10'(mon);
        end
    endtask

    initial begin
        // Reset at time 0 with a charge request (must be ignored), released mid-cycle
        rst_n <= 1'b0; set <= 1'b1; money <= 10'd100; boost <= 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) begin rst_n <= 1'b1; set <= 1'b0; money <= 10'd0; end

        // Empty balance: normal and boost mode (red), nothing to deduct
        repeat (3) tb_drive(0, 0, 0);
        repeat (3) tb_drive(0, 0, 1);
        repeat (2) tb_drive(0, 0, 0);
        // Charge 5, count down in normal mode to 0 and hold
        tb_drive(1, 5, 0);
        repeat (8) tb_drive(0, 7, 0);
        // Charge 1 in boost mode: cannot deduct 2 -> holds at 1, red in boost, not in normal
        tb_drive(1, 1, 1);
        repeat (4) tb_drive(0, 0, 1);
        repeat (2) tb_drive(0, 0, 0);
        repeat (2) tb_drive(0, 0, 1);
        // Charge 4 (odd/even boost countdown), then boost to 0
        tb_drive(1, 4, 1);
        repeat (4) tb_drive(0, 0, 1);
        tb_drive(1, 7, 1);
        repeat (5) tb_drive(0, 0, 1);
        // Charge across the yellow threshold (10 -> 9) in both modes
        tb_drive(1, 12, 0);
        repeat (5) tb_drive(0, 0, 0);
        repeat (6) tb_drive(0, 0, 1);
        // Charge while boost is on (set has priority, no deduction), and money = 0 charge
        tb_drive(1, 3, 1);
        tb_drive(1, 0, 1);
        tb_drive(1, 0, 0);
        // Continuous charging for several cycles
        for (int i = 0; i < 6; i++) tb_drive(1, i * 3 + 1, i % 2);
        // Boost toggling every cycle
        for (int i = 0; i < 30; i++) tb_drive(0, 0, i % 2);
        // Large balance, near the 10-bit limit
        tb_drive(1, 1000, 0);
        repeat (5) tb_drive(0, 0, 1);
        tb_drive(1, 1023, 0);
        repeat (5) tb_drive(0, 0, 0);

        // Asynchronous reset between clock edges with non-zero balance
        @(posedge clk) #2 rst_n <= 1'b0;
        @(posedge clk) #3 rst_n <= 1'b1;
        repeat (3) tb_drive(0, 0, 1);
        tb_drive(1, 6, 0);
        repeat (2) tb_drive(0, 0, 0);
        // Short asynchronous pulse covering no rising edge
        @(posedge clk) #2 rst_n <= 1'b0;
        #5 rst_n <= 1'b1;
        repeat (3) tb_drive(0, 0, 0);
        tb_drive(1, 30, 1);
        repeat (3) tb_drive(0, 0, 1);
        // Reset spanning a rising edge with set active
        tb_drive(1, 50, 0);
        rst_n <= 1'b0;
        tb_drive(1, 50, 0);
        rst_n <= 1'b1;
        repeat (3) tb_drive(0, 0, 0);

        // Random section
        repeat (3000) begin
            m = ($urandom % 4 == 0) ? $urandom % 1024 : $urandom % 16;
            if ($urandom % 2) tb_drive(($urandom % 100) < 12, m, boost);
            else              tb_drive(($urandom % 100) < 12, m, $urandom);
            if ($urandom % 300 == 0) begin
                longp = $urandom & 1;
                @(posedge clk) #2 rst_n <= 1'b0;
                if (longp) begin @(posedge clk); #3 rst_n <= 1'b1; end
                else #4 rst_n <= 1'b1;
            end
        end
        repeat (20) tb_drive(0, 0, 1);

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_remain;
        int errortime_remain;
        int errors_yellow;
        int errortime_yellow;
        int errors_red;
        int errortime_red;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [9:0] money;
    logic       set, boost;
    logic [9:0] remain_ref, remain_dut;
    logic       yellow_ref, yellow_dut;
    logic       red_ref, red_dut;

    stimulus_gen stim1 (.clk, .remain_ref, .rst_n, .money, .set, .boost);
    RefModule good1 (.clk, .rst_n, .money, .set, .boost,
                     .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
    TopModule top_module1 (.clk, .rst_n, .money, .set, .boost,
                           .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { remain_ref, yellow_ref, red_ref } ===
                      ( { remain_ref, yellow_ref, red_ref } ^
                        { remain_dut, yellow_dut, red_dut } ^
                        { remain_ref, yellow_ref, red_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (remain_ref !== (remain_ref ^ remain_dut ^ remain_ref)) begin
            if (stats1.errors_remain == 0) stats1.errortime_remain = $time;
            stats1.errors_remain++;
        end
        if (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref)) begin
            if (stats1.errors_yellow == 0) stats1.errortime_yellow = $time;
            stats1.errors_yellow++;
        end
        if (red_ref !== (red_ref ^ red_dut ^ red_ref)) begin
            if (stats1.errors_red == 0) stats1.errortime_red = $time;
            stats1.errors_red++;
        end
        #1;
    end

    final begin
        if (stats1.errors_remain) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "remain", stats1.errors_remain, stats1.errortime_remain);
        else $display("Hint: Output '%s' has no mismatches.", "remain");
        if (stats1.errors_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", stats1.errors_yellow, stats1.errortime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (stats1.errors_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", stats1.errors_red, stats1.errortime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
