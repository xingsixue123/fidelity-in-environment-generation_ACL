`timescale 1 ps/1 ps

// Combinational ALU control decoder: exhaustive over all 4*128*8 = 4096 input combinations
// (ascending order), followed by 2000 random vectors (random order of changes).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    wire  [3:0] Operation_ref, Operation_dut;

    RefModule good1 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
    TopModule top_module1 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));

    int errors = 0, samples = 0, errortime = 0;
    integer seed = 12345;

    task automatic check();
        samples++;
        if (Operation_ref !== Operation_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    initial begin
        #1;
        for (int i = 0; i < 4096; i++) begin
            {ALUOp, Funct7, Funct3} = i[11:0];
            #5 check();
            #5;
        end
        repeat (2000) begin
            {ALUOp, Funct7, Funct3} = $random(seed);
            if ($unsigned($random(seed)) % 2) Funct7 = ($unsigned($random(seed)) % 2) ? 7'b0100000 : 7'b0000000;
            #5 check();
            #5;
        end
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Operation", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "Operation");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
