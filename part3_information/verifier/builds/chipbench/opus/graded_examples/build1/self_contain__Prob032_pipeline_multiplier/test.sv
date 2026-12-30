`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic       rst_n,
    output logic [3:0] mul_a,
    output logic [3:0] mul_b
);
    int longp;
    initial begin
        // Reset asserted at time 0 with zero inputs, released mid-cycle
        rst_n <= 1'b0; mul_a <= 4'd0; mul_b <= 4'd0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst_n <= 1'b1;
        @(posedge clk) begin mul_a <= 4'd15; mul_b <= 4'd15; end
        @(posedge clk) begin mul_a <= 4'd1;  mul_b <= 4'd0;  end

        // Exhaustive: every operand pair, a new pair every cycle (full throughput)
        for (int i = 0; i < 256; i++) @(posedge clk) {mul_a, mul_b} <= i[7:0];
        // Held inputs for several cycles
        @(posedge clk) begin mul_a <= 4'd13; mul_b <= 4'd11; end
        repeat (4) @(posedge clk);
        // Single-bit operands (each partial product alone) and extremes
        for (int i = 0; i < 4; i++)
            for (int j = 0; j < 4; j++)
                @(posedge clk) begin mul_a <= 4'd15; mul_b <= 4'(1 << j); end
        for (int i = 0; i < 16; i++) @(posedge clk) begin mul_a <= 4'(i); mul_b <= 4'(15 - i); end

        // Asynchronous reset between clock edges with a full pipeline and non-zero inputs
        @(posedge clk) begin mul_a <= 4'd12; mul_b <= 4'd9; end
        @(posedge clk) begin mul_a <= 4'd7;  mul_b <= 4'd14; end
        #2 rst_n <= 1'b0;
        @(posedge clk) begin mul_a <= 4'd11; mul_b <= 4'd6; end
        #3 rst_n <= 1'b1;
        @(posedge clk) begin mul_a <= 4'd5; mul_b <= 4'd3; end
        repeat (4) @(posedge clk);
        // Short asynchronous pulse covering no rising edge
        @(posedge clk) begin mul_a <= 4'd15; mul_b <= 4'd13; end
        @(posedge clk) begin mul_a <= 4'd9;  mul_b <= 4'd10; end
        #2 rst_n <= 1'b0;
        #5 rst_n <= 1'b1;
        @(posedge clk) begin mul_a <= 4'd3; mul_b <= 4'd4; end
        repeat (4) @(posedge clk);

        // Random section with occasional asynchronous resets
        repeat (1500) @(posedge clk) begin
            mul_a <= ($urandom % 8 == 0) ? 4'd15 : 4'($urandom);
            mul_b <= ($urandom % 8 == 0) ? 4'd15 : 4'($urandom);
            if ($urandom % 100 == 0) begin
                longp = $urandom & 1;
                #2 rst_n <= 1'b0;
                if (longp) begin @(posedge clk); #3 rst_n <= 1'b1; end
                else #4 rst_n <= 1'b1;
            end
        end
        repeat (3) @(posedge clk);

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_mul_out;
        int errortime_mul_out;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [3:0] mul_a, mul_b;
    logic [7:0] mul_out_ref, mul_out_dut;

    stimulus_gen stim1 (.clk, .rst_n, .mul_a, .mul_b);
    RefModule good1 (.clk, .rst_n, .mul_a, .mul_b, .mul_out(mul_out_ref));
    TopModule top_module1 (.clk, .rst_n, .mul_a, .mul_b, .mul_out(mul_out_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { mul_out_ref } === ( { mul_out_ref } ^ { mul_out_dut } ^ { mul_out_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (mul_out_ref !== (mul_out_ref ^ mul_out_dut ^ mul_out_ref)) begin
            if (stats1.errors_mul_out == 0) stats1.errortime_mul_out = $time;
            stats1.errors_mul_out++;
        end
        #1;
    end

    final begin
        if (stats1.errors_mul_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mul_out", stats1.errors_mul_out, stats1.errortime_mul_out);
        else $display("Hint: Output '%s' has no mismatches.", "mul_out");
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
