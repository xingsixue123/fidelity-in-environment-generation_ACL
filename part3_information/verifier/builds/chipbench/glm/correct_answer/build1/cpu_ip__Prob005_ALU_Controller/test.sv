`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic [1:0] ALUOp;
    logic [6:0] Funct7;
    logic [2:0] Funct3;
    wire [3:0] ref_Operation;
    wire [3:0] cand_Operation;

    RefModule reference (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(ref_Operation)
    );

    TopModule candidate (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(cand_Operation)
    );

    initial ALUOp = '0;
    initial Funct7 = '0;
    initial Funct3 = '0;

    task automatic randomize_inputs(input integer step);
        begin
            ALUOp = $urandom % (2 ** (1 + 1));
            Funct7 = $urandom % (2 ** (6 + 1));
            Funct3 = $urandom % (2 ** (2 + 1));
        end
    endtask


    initial begin
        #49;
        samples = samples + 1;
        if (ref_Operation !== cand_Operation) errors = errors + 1;
        #1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            #10;
            #1;
            randomize_inputs(cycle);
            #8;
            samples = samples + 1;
            if (ref_Operation !== cand_Operation) errors = errors + 1;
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
