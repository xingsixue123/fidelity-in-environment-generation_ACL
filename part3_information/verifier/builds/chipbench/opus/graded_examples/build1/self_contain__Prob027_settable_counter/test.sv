`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic       rst_n,
    output logic       set,
    output logic [3:0] set_num
);
    int longp;
    initial begin
        // Reset asserted at time 0 (set active and set_num non-zero: must be ignored)
        rst_n <= 1'b0; set <= 1'b1; set_num <= 4'd7;
        repeat (2) @(posedge clk);
        set <= 1'b0;
        @(negedge clk) rst_n <= 1'b1;     // release away from the rising edge

        // Free counting: more than two full wrap-arounds
        repeat (40) @(posedge clk);

        // Single-cycle set to every value
        for (int i = 0; i < 16; i++) begin
            @(posedge clk) begin set <= 1'b1; set_num <= i[3:0]; end
            @(posedge clk) set <= 1'b0;
            repeat (2) @(posedge clk);
        end
        // Back-to-back sets with different values, then held set
        for (int i = 0; i < 16; i++) @(posedge clk) begin set <= 1'b1; set_num <= 4'(15 - i); end
        @(posedge clk) begin set <= 1'b1; set_num <= 4'd0; end
        repeat (5) @(posedge clk);
        @(posedge clk) set_num <= 4'd15;
        repeat (4) @(posedge clk);
        @(posedge clk) set <= 1'b0;
        repeat (20) @(posedge clk);
        // set to the value the counter would reach anyway, and to F (wrap next)
        @(posedge clk) begin set <= 1'b1; set_num <= 4'd15; end
        @(posedge clk) set <= 1'b0;
        repeat (3) @(posedge clk);

        // Asynchronous reset asserted/released between clock edges
        #2 rst_n <= 1'b0;
        @(posedge clk);
        #3 rst_n <= 1'b1;
        repeat (10) @(posedge clk);
        // Short asynchronous pulse covering no rising edge
        #2 rst_n <= 1'b0;
        #5 rst_n <= 1'b1;
        repeat (7) @(posedge clk);
        // Reset while set is active
        @(posedge clk) begin set <= 1'b1; set_num <= 4'd9; end
        #3 rst_n <= 1'b0;
        @(posedge clk);
        @(negedge clk) rst_n <= 1'b1;
        @(posedge clk) set <= 1'b0;
        repeat (6) @(posedge clk);

        // Random section: set ~30% of cycles, occasional reset
        repeat (1500) @(posedge clk) begin
            set     <= ($urandom % 10) < 3;
            set_num <= ($urandom % 4 == 0) ? (($urandom & 1) ? 4'd0 : 4'd15) : 4'($urandom);
            if ($urandom % 150 == 0) begin
                longp = $urandom & 1;
                #2 rst_n <= 1'b0;
                if (longp) begin @(posedge clk); #3 rst_n <= 1'b1; end
                else #4 rst_n <= 1'b1;
            end
        end
        set <= 1'b0;
        repeat (20) @(posedge clk);

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_zero;
        int errortime_zero;
        int errors_number;
        int errortime_number;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic       set;
    logic [3:0] set_num;
    logic       zero_ref, zero_dut;
    logic [3:0] number_ref, number_dut;

    stimulus_gen stim1 (.clk, .rst_n, .set, .set_num);
    RefModule good1 (.clk, .rst_n, .set, .set_num, .zero(zero_ref), .number(number_ref));
    TopModule top_module1 (.clk, .rst_n, .set, .set_num, .zero(zero_dut), .number(number_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { zero_ref, number_ref } ===
                      ( { zero_ref, number_ref } ^ { zero_dut, number_dut } ^ { zero_ref, number_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (zero_ref !== (zero_ref ^ zero_dut ^ zero_ref)) begin
            if (stats1.errors_zero == 0) stats1.errortime_zero = $time;
            stats1.errors_zero++;
        end
        if (number_ref !== (number_ref ^ number_dut ^ number_ref)) begin
            if (stats1.errors_number == 0) stats1.errortime_number = $time;
            stats1.errors_number++;
        end
        #1;
    end

    final begin
        if (stats1.errors_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", stats1.errors_zero, stats1.errortime_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
        if (stats1.errors_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", stats1.errors_number, stats1.errortime_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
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
