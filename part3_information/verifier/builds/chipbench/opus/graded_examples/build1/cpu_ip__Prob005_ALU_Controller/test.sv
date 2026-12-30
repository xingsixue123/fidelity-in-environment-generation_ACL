`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic [1:0] ALUOp,
    output logic [6:0] Funct7,
    output logic [2:0] Funct3
);
    logic [6:0] f7c [0:5];

    initial begin
        f7c[0] = 7'b0000000; f7c[1] = 7'b0100000; f7c[2] = 7'b0000001;
        f7c[3] = 7'b0100001; f7c[4] = 7'b1100000; f7c[5] = 7'b1111111;

        ALUOp <= 2'b00; Funct7 <= 7'b0000000; Funct3 <= 3'b000;

        // Directed: every ALUOp/Funct3 row with standard and non-standard Funct7 values
        for (int a = 0; a < 4; a++)
            for (int f3 = 0; f3 < 8; f3++)
                for (int k = 0; k < 6; k++) begin
                    @(posedge clk);
                    ALUOp <= a[1:0]; Funct3 <= f3[2:0]; Funct7 <= f7c[k];
                end

        // Exhaustive: all 4096 input combinations
        for (int i = 0; i < 4096; i++) begin
            @(posedge clk);
            {ALUOp, Funct7, Funct3} <= i[11:0];
        end

        // Random, biased towards the Funct7 values that matter
        repeat (500) begin
            @(posedge clk);
            ALUOp <= $urandom; Funct3 <= $urandom;
            Funct7 <= ($urandom_range(0, 1) == 0) ? f7c[$urandom_range(0, 5)] : 7'($urandom);
        end
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_Operation;
        int errortime_Operation;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    logic [3:0] Operation_ref, Operation_dut;

    stimulus_gen stim1 (.clk, .ALUOp, .Funct7, .Funct3);
    RefModule good1 (.ALUOp, .Funct7, .Funct3, .Operation(Operation_ref));
    TopModule top_module1 (.ALUOp, .Funct7, .Funct3, .Operation(Operation_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { Operation_ref } === ( { Operation_ref } ^ { Operation_dut } ^ { Operation_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (Operation_ref !== (Operation_ref ^ Operation_dut ^ Operation_ref)) begin
            if (stats1.errors_Operation == 0) stats1.errortime_Operation = $time;
            stats1.errors_Operation++;
        end
        #1;
    end

    final begin
        if (stats1.errors_Operation) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Operation", stats1.errors_Operation, stats1.errortime_Operation);
        else $display("Hint: Output '%s' has no mismatches.", "Operation");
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
