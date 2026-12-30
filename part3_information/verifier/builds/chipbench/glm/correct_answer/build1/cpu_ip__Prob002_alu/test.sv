`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic [31:0] SrcA;
    logic [31:0] SrcB;
    logic [3:0] Operation;
    wire [31:0] ref_ALUResult;
    wire [31:0] cand_ALUResult;

    RefModule reference (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ref_ALUResult)
    );

    TopModule candidate (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(cand_ALUResult)
    );

    initial SrcA = '0;
    initial SrcB = '0;
    initial Operation = '0;

    task automatic randomize_inputs(input integer step);
        begin
            SrcA = $urandom % (2 ** (31 + 1));
            SrcB = $urandom % (2 ** (31 + 1));
            Operation = $urandom % (2 ** (3 + 1));
        end
    endtask


    initial begin
        #49;
        samples = samples + 1;
        if (ref_ALUResult !== cand_ALUResult) errors = errors + 1;
        #1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            #10;
            #1;
            randomize_inputs(cycle);
            #8;
            samples = samples + 1;
            if (ref_ALUResult !== cand_ALUResult) errors = errors + 1;
        end
        #20;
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
