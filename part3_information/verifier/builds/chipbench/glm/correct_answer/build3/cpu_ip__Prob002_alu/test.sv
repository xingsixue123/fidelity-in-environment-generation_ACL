`timescale 1 ps/1 ps

module stimulus_gen (
    output logic [31:0] SrcA,
    output logic [31:0] SrcB,
    output logic [3:0] Operation,
    input wire [31:0] ALUResult
);
    initial begin
        Operation <= 0; SrcA <= 32'h80000000; SrcB <= 32'hffffffff; #2;
        repeat (2000) begin Operation <= $urandom; SrcA <= $urandom; SrcB <= $urandom; #2; end
        #2;
    end
endmodule

module tb;
     logic [31:0] SrcA;
     logic [31:0] SrcB;
     logic [3:0] Operation;
     wire [31:0] ALUResult_ref;
     wire [31:0] ALUResult_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (ALUResult_ref === ALUResult_dut);
    stimulus_gen stim1 (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation)
    );

    RefModule good1 (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_ref)
    );

    TopModule top_module1 (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_dut)
    );

    always @(SrcA or SrcB or Operation) begin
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
