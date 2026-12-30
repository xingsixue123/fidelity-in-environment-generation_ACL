`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    logic [7-1:0] Opcode;
    logic ALUSrc_ref, ALUSrc_dut;
    logic MemtoReg_ref, MemtoReg_dut;
    logic RegWrite_ref, RegWrite_dut;
    logic MemRead_ref, MemRead_dut;
    logic MemWrite_ref, MemWrite_dut;
    logic [2-1:0] ALUOp_ref, ALUOp_dut;
    logic Branch_ref, Branch_dut;
    logic JalrSel_ref, JalrSel_dut;
    logic [2-1:0] RWSel_ref, RWSel_dut;


    task drive_inputs;
        begin
            Opcode = $urandom;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({ALUSrc_ref, MemtoReg_ref, RegWrite_ref, MemRead_ref, MemWrite_ref, ALUOp_ref, Branch_ref, JalrSel_ref, RWSel_ref}) !== ({ALUSrc_dut, MemtoReg_dut, RegWrite_dut, MemRead_dut, MemWrite_dut, ALUOp_dut, Branch_dut, JalrSel_dut, RWSel_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask





    RefModule reference (
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_ref),
        .MemtoReg(MemtoReg_ref),
        .RegWrite(RegWrite_ref),
        .MemRead(MemRead_ref),
        .MemWrite(MemWrite_ref),
        .ALUOp(ALUOp_ref),
        .Branch(Branch_ref),
        .JalrSel(JalrSel_ref),
        .RWSel(RWSel_ref)
    );

    TopModule candidate (
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_dut),
        .MemtoReg(MemtoReg_dut),
        .RegWrite(RegWrite_dut),
        .MemRead(MemRead_dut),
        .MemWrite(MemWrite_dut),
        .ALUOp(ALUOp_dut),
        .Branch(Branch_dut),
        .JalrSel(JalrSel_dut),
        .RWSel(RWSel_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        Opcode = '0;

        repeat (5000) begin

            drive_inputs;
            #1;
            take_sample;
            drive_inputs;
            #1;
            take_sample;
        end
        #10;
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule

