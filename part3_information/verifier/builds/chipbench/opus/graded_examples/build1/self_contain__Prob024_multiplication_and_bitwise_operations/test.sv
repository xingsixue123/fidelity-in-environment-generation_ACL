`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic [7:0] A
);
    initial begin
        // Directed corner values
        A <= 8'h00;
        @(posedge clk) A <= 8'h01;
        @(posedge clk) A <= 8'hFF;
        @(posedge clk) A <= 8'h80;
        @(posedge clk) A <= 8'h7F;
        @(posedge clk) A <= 8'h40;
        @(posedge clk) A <= 8'hC0;
        @(posedge clk) A <= 8'hFB;
        // Exhaustive: all 256 values
        for (int i = 0; i < 256; i++) begin
            @(posedge clk);
            A <= i[7:0];
        end
        // Random
        repeat (200) @(posedge clk) A <= $urandom;
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_B;
        int errortime_B;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [7:0]  A;
    logic [15:0] B_ref, B_dut;

    stimulus_gen stim1 (.clk, .A);
    RefModule good1       (.A(A), .B(B_ref));
    TopModule top_module1 (.A(A), .B(B_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { B_ref } === ( { B_ref } ^ { B_dut } ^ { B_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (B_ref !== (B_ref ^ B_dut ^ B_ref)) begin
            if (stats1.errors_B == 0) stats1.errortime_B = $time;
            stats1.errors_B++;
        end
        #1;
    end

    final begin
        if (stats1.errors_B) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "B", stats1.errors_B, stats1.errortime_B);
        else $display("Hint: Output '%s' has no mismatches.", "B");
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
