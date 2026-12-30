`timescale 1 ps/1 ps

module stimulus_gen (
    input              clk,
    output logic [3:0] A_in,
    output logic [3:0] B_in,
    output logic       C_1
);
    initial begin
        A_in <= 4'd0; B_in <= 4'd0; C_1 <= 1'b0;
        // Directed: carry ripple through all bits, max values, carry-in only
        @(posedge clk); A_in <= 4'hF; B_in <= 4'h0; C_1 <= 1'b1;
        @(posedge clk); A_in <= 4'hF; B_in <= 4'hF; C_1 <= 1'b1;
        @(posedge clk); A_in <= 4'hF; B_in <= 4'hF; C_1 <= 1'b0;
        @(posedge clk); A_in <= 4'h0; B_in <= 4'h0; C_1 <= 1'b1;
        @(posedge clk); A_in <= 4'h5; B_in <= 4'hA; C_1 <= 1'b1;
        @(posedge clk); A_in <= 4'h8; B_in <= 4'h8; C_1 <= 1'b0;
        // Exhaustive: every input combination (2^9)
        for (int i = 0; i < 512; i++) begin
            @(posedge clk);
            {C_1, A_in, B_in} <= i[8:0];
        end
        // Random
        repeat (300) @(posedge clk) {C_1, A_in, B_in} <= $urandom;
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_S;
        int errortime_S;
        int errors_CO;
        int errortime_CO;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [3:0] A_in, B_in;
    logic       C_1;
    logic [3:0] S_ref, S_dut;
    logic       CO_ref, CO_dut;

    stimulus_gen stim1 (.clk, .A_in, .B_in, .C_1);
    RefModule good1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule top_module1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { S_ref, CO_ref } === ( { S_ref, CO_ref } ^ { S_dut, CO_dut } ^ { S_ref, CO_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (S_ref !== (S_ref ^ S_dut ^ S_ref)) begin
            if (stats1.errors_S == 0) stats1.errortime_S = $time;
            stats1.errors_S++;
        end
        if (CO_ref !== (CO_ref ^ CO_dut ^ CO_ref)) begin
            if (stats1.errors_CO == 0) stats1.errortime_CO = $time;
            stats1.errors_CO++;
        end
        #1;
    end

    final begin
        if (stats1.errors_S) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "S", stats1.errors_S, stats1.errortime_S);
        else $display("Hint: Output '%s' has no mismatches.", "S");
        if (stats1.errors_CO) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "CO", stats1.errors_CO, stats1.errortime_CO);
        else $display("Hint: Output '%s' has no mismatches.", "CO");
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
