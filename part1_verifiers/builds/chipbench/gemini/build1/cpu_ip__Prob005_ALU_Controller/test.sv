`timescale 1 ps/1 ps

module tb();
    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    logic [3:0] Operation_ref, Operation_dut;

    RefModule good1 (
        .ALUOp     (ALUOp),
        .Funct7    (Funct7),
        .Funct3    (Funct3),
        .Operation (Operation_ref)
    );

    TopModule top_module1 (
        .ALUOp     (ALUOp),
        .Funct7    (Funct7),
        .Funct3    (Funct3),
        .Operation (Operation_dut)
    );

    wire tb_match = (Operation_ref === (Operation_ref ^ Operation_dut ^ Operation_ref));

    int errors = 0;
    int samples = 0;

    initial begin
        int v;
        // Exhaustively test all 2^12 = 4096 combinations of {ALUOp, Funct3, Funct7}
        for (v = 0; v < 4096; v++) begin
            {ALUOp, Funct3, Funct7} = v[11:0];
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: ALUOp=%b Funct3=%b Funct7=%b ref=%b dut=%b",
                             $time, ALUOp, Funct3, Funct7, Operation_ref, Operation_dut);
                errors++;
            end
            #5;
        end
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
