`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic [8:0] Cur_PC;
    logic [31:0] Imm;
    logic JalrSel;
    logic Branch;
    logic [31:0] AluResult;
    wire [31:0] ref_PC_Imm;
    wire [31:0] cand_PC_Imm;
    wire [31:0] ref_PC_Four;
    wire [31:0] cand_PC_Four;
    wire [31:0] ref_BrPC;
    wire [31:0] cand_BrPC;
    wire  ref_PcSel;
    wire  cand_PcSel;

    RefModule reference (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(ref_PC_Imm),
        .PC_Four(ref_PC_Four),
        .BrPC(ref_BrPC),
        .PcSel(ref_PcSel)
    );

    TopModule candidate (
        .Cur_PC(Cur_PC),
        .Imm(Imm),
        .JalrSel(JalrSel),
        .Branch(Branch),
        .AluResult(AluResult),
        .PC_Imm(cand_PC_Imm),
        .PC_Four(cand_PC_Four),
        .BrPC(cand_BrPC),
        .PcSel(cand_PcSel)
    );

    initial Cur_PC = '0;
    initial Imm = '0;
    initial JalrSel = '0;
    initial Branch = '0;
    initial AluResult = '0;

    task automatic randomize_inputs(input integer step);
        begin
            Cur_PC = $urandom % (2 ** (8 + 1));
            Imm = $urandom % (2 ** (31 + 1));
            JalrSel = $urandom & 1;
            Branch = $urandom & 1;
            AluResult = $urandom % (2 ** (31 + 1));
        end
    endtask


    initial begin
        #49;
        samples = samples + 1;
        if (ref_PC_Imm !== cand_PC_Imm || ref_PC_Four !== cand_PC_Four || ref_BrPC !== cand_BrPC || ref_PcSel !== cand_PcSel) errors = errors + 1;
        #1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            #10;
            #1;
            randomize_inputs(cycle);
            #8;
            samples = samples + 1;
            if (ref_PC_Imm !== cand_PC_Imm || ref_PC_Four !== cand_PC_Four || ref_BrPC !== cand_BrPC || ref_PcSel !== cand_PcSel) errors = errors + 1;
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
