`timescale 1 ps/1 ps

// Combinational ALU-control decoder: exhaustive over all 2*3*7 = 4096 input
// combinations (ascending, then twice in random order), Operation compared
// 4 time units after every change.
module tb();

    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    wire  [3:0] Operation_ref, Operation_dut;

    RefModule good1 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
    TopModule top_module1 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));

    int errors = 0, errortime = 0, samples = 0;

    task automatic apply(input [11:0] v);
        {ALUOp, Funct3, Funct7} = v;
        #4;
        samples++;
        if (Operation_ref !== (Operation_ref ^ Operation_dut ^ Operation_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (errors <= 5) $display("Hint: mismatch ALUOp=%b Funct3=%b Funct7=%b expected %b got %b", ALUOp, Funct3, Funct7, Operation_ref, Operation_dut);
        end
        #6;
    endtask

    initial begin
        for (int v = 0; v < 4096; v++) apply(v);
        repeat (8192) apply($urandom);
        #10 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Operation", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "Operation");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
