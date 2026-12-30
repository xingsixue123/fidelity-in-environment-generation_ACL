`timescale 1 ps/1 ps

module stimulus_gen (
    output logic [1:0] ALUOp,
    output logic [6:0] Funct7,
    output logic [2:0] Funct3,
    input wire [3:0] Operation
);
    initial begin
        integer op, f7, f3;
        for (op=0; op<4; op=op+1) for (f7=0; f7<128; f7=f7+1) for (f3=0; f3<8; f3=f3+1) begin
            ALUOp <= op; Funct7 <= f7; Funct3 <= f3; #2;
        end
        #2;
    end
endmodule

module tb;
     logic [1:0] ALUOp;
     logic [6:0] Funct7;
     logic [2:0] Funct3;
     wire [3:0] Operation_ref;
     wire [3:0] Operation_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (Operation_ref === Operation_dut);
    stimulus_gen stim1 (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3)
    );

    RefModule good1 (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_ref)
    );

    TopModule top_module1 (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_dut)
    );

    always @(ALUOp or Funct7 or Funct3) begin
        #1;
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #700000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
