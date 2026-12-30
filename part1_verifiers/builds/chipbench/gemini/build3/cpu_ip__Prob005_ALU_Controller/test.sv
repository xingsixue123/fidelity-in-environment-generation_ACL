`timescale 1ps/1ps

module tb;

    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;

    wire [3:0] Operation_ref;
    wire [3:0] Operation_dut;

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

    int errors = 0;
    int samples = 0;

    wire tb_match = (Operation_ref === (Operation_ref ^ Operation_dut ^ Operation_ref));

    integer idx;

    initial begin
        // Exhaustively test all 4096 combinations of {ALUOp, Funct7, Funct3}
        for (idx = 0; idx < 4096; idx = idx + 1) begin
            {ALUOp, Funct7, Funct3} = idx[11:0];
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: ALUOp=%b Funct7=%b Funct3=%b ref=%b dut=%b",
                             $time, ALUOp, Funct7, Funct3, Operation_ref, Operation_dut);
                errors++;
            end
            #5;
        end

        #1 $finish;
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
