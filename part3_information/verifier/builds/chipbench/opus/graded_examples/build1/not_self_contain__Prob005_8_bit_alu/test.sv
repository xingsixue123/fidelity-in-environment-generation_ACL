`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic [7:0] in_A,
    output logic [7:0] in_B,
    output logic [1:0] in_operation
);
    logic [7:0] corner [0:9];
    initial begin
        corner[0] = 8'h00; corner[1] = 8'hFF; corner[2] = 8'h01; corner[3] = 8'h80;
        corner[4] = 8'h7F; corner[5] = 8'hFE; corner[6] = 8'hAA; corner[7] = 8'h55;
        corner[8] = 8'hAC; corner[9] = 8'h3A;

        // Example values from the specification, all four operations
        in_A <= 8'b10101100; in_B <= 8'b00111010; in_operation <= 2'b00;
        repeat (4) @(posedge clk) in_operation <= in_operation + 2'd1;

        // Corner operands (carry out of bit 7, overflow, equal operands, all ones/zeros)
        for (int op = 0; op < 4; op++)
            for (int i = 0; i < 10; i++)
                for (int j = 0; j < 10; j++) begin
                    @(posedge clk);
                    in_operation <= op[1:0]; in_A <= corner[i]; in_B <= corner[j];
                end

        // Exhaustive over all (in_A, in_B) pairs for both arithmetic operations:
        // addition is applied at posedge, A + ~B at the following negedge.
        for (int k = 0; k < 65536; k++) begin
            @(posedge clk);
            {in_A, in_B} <= k[15:0]; in_operation <= 2'b10;
            @(negedge clk);
            in_operation <= 2'b11;
        end

        // Logic operations (bitwise, so random + corners suffice): AND at posedge, OR at negedge
        repeat (3000) begin
            @(posedge clk);
            in_A <= $urandom; in_B <= $urandom; in_operation <= 2'b00;
            @(negedge clk);
            in_operation <= 2'b01;
        end

        // Fully random
        repeat (1000) begin
            @(posedge clk);
            in_A <= $urandom; in_B <= $urandom; in_operation <= $urandom;
        end
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_out_c;
        int errortime_out_c;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [7:0] in_A, in_B;
    logic [1:0] in_operation;
    logic [7:0] out_c_ref, out_c_dut;

    stimulus_gen stim1 (.clk, .in_A, .in_B, .in_operation);
    RefModule good1 (.in_A, .in_B, .in_operation, .out_c(out_c_ref));
    TopModule top_module1 (.in_A, .in_B, .in_operation, .out_c(out_c_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { out_c_ref } === ( { out_c_ref } ^ { out_c_dut } ^ { out_c_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (out_c_ref !== (out_c_ref ^ out_c_dut ^ out_c_ref)) begin
            if (stats1.errors_out_c == 0) stats1.errortime_out_c = $time;
            stats1.errors_out_c++;
        end
        #1;
    end

    final begin
        if (stats1.errors_out_c) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out_c", stats1.errors_out_c, stats1.errortime_out_c);
        else $display("Hint: Output '%s' has no mismatches.", "out_c");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
